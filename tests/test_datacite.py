import datetime
import json
import os
import unittest

from adsingestschema import ads_schema_validator

from adsingestp.ingest_exceptions import MissingTitleException
from adsingestp.parsers import datacite

TIMESTAMP_FMT = "%Y-%m-%dT%H:%M:%S.%fZ"


class TestDatacite(unittest.TestCase):
    def setUp(self):
        stubdata_dir = os.path.join(os.path.dirname(__file__), "stubdata/")
        self.inputdir = os.path.join(stubdata_dir, "input")
        self.outputdir = os.path.join(stubdata_dir, "output")
        self.maxDiff = None

    def test_title_languages(self):
        parser = datacite.DataciteParser()
        cases = [
            ("<title>Stars</title>", {"textEnglish": "Stars"}),
            (
                '<title xml:lang="fr">Les étoiles</title>',
                {"textNative": "Les étoiles", "langNative": "fr"},
            ),
            (
                '<title xml:lang="fr">Les étoiles</title><title xml:lang="en-GB">Stars</title>',
                {"textEnglish": "Stars", "textNative": "Les étoiles", "langNative": "fr"},
            ),
            ('<title xml:lang="en-GB">Stars</title>', {"textEnglish": "Stars"}),
            (
                '<title>Untagged</title><title xml:lang="en">Stars</title>',
                {"textEnglish": "Stars"},
            ),
            ('<title>Stars</title><title xml:lang="en">  </title>', {"textEnglish": "Stars"}),
            (
                '<title xml:lang="fr"/><title xml:lang="de">Sterne</title>',
                {"textNative": "Sterne", "langNative": "de"},
            ),
        ]
        for titles, expected in cases:
            with self.subTest(titles=titles):
                xml = f"""<resource>
                    <titles>{titles}</titles>
                    <publisher>Example</publisher>
                    <publicationYear>2024</publicationYear>
                </resource>"""
                parsed = parser.parse(xml.encode("utf-8"))
                ads_schema_validator().validate(parsed)
                self.assertEqual(parsed["title"], expected)

    def test_blank_title(self):
        xml = b"<resource><titles><title>  </title></titles></resource>"
        with self.assertRaises(MissingTitleException):
            datacite.DataciteParser().parse(xml)

    def test_datacite(self):
        filenames = [
            "datacite_schema4.1_example-full",
            "datacite_schema3.1_example-full",
            "datacite_schema4.1_example-software",
            "datacite_schema4_example-habanero-pdsdataset",
            "datacite_null_valueuri",
            "datacite-metadata-sample-v2.0",
            "datacite-ornldaac-kernel2.2-0010",
            "datacite_malformed_affil",
            "zenodo_test",
            "zenodo_test2",
            "zenodo_test3",
            "zenodo_test4",
        ]
        for f in filenames:
            test_infile = os.path.join(self.inputdir, f + ".xml")
            test_outfile = os.path.join(self.outputdir, f + ".json")
            parser = datacite.DataciteParser()

            with open(test_infile, "rb") as fp:
                input_data = fp.read()

            parsed = parser.parse(input_data)

            with open(test_outfile, "rb") as fp:
                output_text = fp.read()
                output_data = json.loads(output_text)

            # make sure this is valid schema
            try:
                ads_schema_validator().validate(parsed)
            except Exception:
                self.fail("Schema validation failed")
                pass

            # this field won't match the test data, so check and then discard
            time_difference = (
                datetime.datetime.strptime(parsed["recordData"]["parsedTime"], TIMESTAMP_FMT)
                - datetime.datetime.utcnow()
            )
            parsed["recordData"]["parsedTime"] = ""
            self.assertTrue(abs(time_difference) < datetime.timedelta(seconds=10))

            self.assertEqual(parsed, output_data)
