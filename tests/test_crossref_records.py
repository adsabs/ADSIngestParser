"""Crossref Unixref records without a journal or book container."""

import unittest

from adsingestschema import ads_schema_validator

from adsingestp.ingest_exceptions import TooManyDocumentsException, WrongSchemaException
from adsingestp.parsers.crossref import CrossrefParser


def record(content):
    return (
        "<doi_records><doi_record><crossref>" + content + "</crossref></doi_record></doi_records>"
    ).encode("utf-8")


PERSON = """
<person_name sequence="first" contributor_role="author">
  <given_name>A.</given_name><surname>Lee</surname>
  <ORCID>https://orcid.org/0000-0002-1825-0097</ORCID>
</person_name>"""

THESIS = """
<dissertation>
  {author}
  <titles><title>Observing the night sky</title></titles>
  <approval_date><month>4</month><year>2020</year></approval_date>
  <institution><institution_name>Example University</institution_name></institution>
  {degree}
  <isbn media_type="print">9780000000002</isbn>
  <doi_data><doi>10.5555/thesis</doi><resource>https://example.org/thesis</resource></doi_data>
</dissertation>"""

COMPONENT = """
<component parent_relation="isPartOf">
  <titles><title>Figure 1</title></titles>
  <description>Light curve in the visible band</description>
  <doi_data><doi>10.5555/fig1</doi><resource>https://example.org/figure</resource></doi_data>
</component>"""


class TestCrossrefRecords(unittest.TestCase):
    def parse(self, content):
        parsed = CrossrefParser().parse(record(content))
        ads_schema_validator().validate(parsed)
        return parsed

    def test_dissertation(self):
        result = self.parse(THESIS.format(author=PERSON, degree="<degree>Ph.D.</degree>"))
        self.assertEqual(result["doctype"], "phdthesis")
        self.assertEqual(result["authors"][0]["name"]["surname"], "Lee")
        self.assertEqual(result["authors"][0]["attrib"]["orcid"], "0000-0002-1825-0097")
        self.assertEqual(result["publication"]["publisher"], "Example University")
        self.assertEqual(result["publication"]["pubYear"], "2020")
        self.assertEqual(
            result["pubDate"],
            {"otherDate": [{"otherDateType": "approval", "otherDateValue": "2020-04-00"}]},
        )
        self.assertEqual(result["persistentIDs"][0]["DOI"], "10.5555/thesis")
        self.assertEqual(result["persistentIDs"][0]["ISBN"][0]["isbnString"], "9780000000002")

    def test_wrapped_contributors_and_degree(self):
        for degree, expected in [
            ("Master of Science", "mastersthesis"),
            ("M.Sc.", "mastersthesis"),
            ("Doctor of Philosophy", "phdthesis"),
            ("Unknown qualification", "misc"),
            ("", "misc"),
        ]:
            with self.subTest(degree=degree):
                result = self.parse(
                    THESIS.format(
                        author="<contributors>" + PERSON + "</contributors>",
                        degree="<degree>" + degree + "</degree>" if degree else "",
                    )
                )
                self.assertEqual(result["doctype"], expected)
                self.assertEqual(len(result["authors"]), 1)

    def test_standalone_component(self):
        result = self.parse(
            '<sa_component parent_doi="10.5555/paper"><component_list>'
            + COMPONENT
            + "</component_list></sa_component>"
        )
        self.assertEqual(result["doctype"], "misc")
        self.assertEqual(result["title"]["textEnglish"], "Figure 1")
        self.assertEqual(result["abstract"]["textEnglish"], "Light curve in the visible band")
        self.assertEqual(result["persistentIDs"], [{"DOI": "10.5555/fig1"}])
        self.assertEqual(result["esources"][0]["location"], "https://example.org/figure")
        self.assertEqual(
            result["relatedTo"], [{"relationship": "related", "relatedDocID": "10.5555/paper"}]
        )

    def test_component_without_parent_or_title(self):
        content = COMPONENT.replace("<titles><title>Figure 1</title></titles>", "")
        result = self.parse(
            "<sa_component><component_list>" + content + "</component_list></sa_component>"
        )
        self.assertNotIn("relatedTo", result)
        self.assertEqual(result["title"]["textEnglish"], "Light curve in the visible band")
        self.assertNotIn("abstract", result)

    def test_ambiguous_and_incomplete_input(self):
        with self.assertRaises(TooManyDocumentsException):
            self.parse(
                "<sa_component><component_list>"
                + COMPONENT * 2
                + "</component_list></sa_component>"
            )
        for content in (
            "<sa_component/>",
            "<sa_component><component_list/></sa_component>",
            "<dissertation/><sa_component/>",
            "<sa_component><component_list><component/></component_list></sa_component>",
        ):
            with self.subTest(content=content), self.assertRaises(WrongSchemaException):
                self.parse(content)

    def test_reuse_parser(self):
        parser = CrossrefParser()
        parser.parse(record(THESIS.format(author=PERSON, degree="<degree>PhD</degree>")))
        result = parser.parse(
            record(
                "<sa_component><component_list>" + COMPONENT + "</component_list></sa_component>"
            )
        )
        self.assertNotIn("authors", result)
        self.assertNotIn("pubYear", result["publication"])
        self.assertEqual(result["persistentIDs"], [{"DOI": "10.5555/fig1"}])
