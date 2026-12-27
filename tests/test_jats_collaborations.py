"""Regression tests for nested JATS collaborations (issue #193)."""

import pytest
from adsingestschema import ads_schema_validator
from bs4 import BeautifulSoup

from adsingestp.parsers.jats import JATSAffils, JATSParser


def parse_authors(contribs, affiliations=""):
    xml = f"<article-meta><contrib-group>{contribs}</contrib-group>{affiliations}</article-meta>"
    return JATSAffils().parse(BeautifulSoup(xml, "xml"))["authors"]


def names(authors):
    return [(author["surname"], author.get("collab")) for author in authors]


def test_nested_groups_preserve_order_and_metadata():
    authors = parse_authors(
        """
        <contrib contrib-type="collab"><collab>OGLE<contrib-group>
          <contrib><name><surname>First</surname></name><xref ref-type="aff" rid="a"/></contrib>
          <contrib contrib-type="collab"><collab>MOA<contrib-group>
            <contrib id="author2" corresp="yes">
              <name><surname>Second</surname></name>
              <xref ref-type="aff" rid="b"/>
              <contrib-id contrib-id-type="orcid">0000-0002-1825-0097</contrib-id>
              <email>second@example.org</email>
            </contrib>
          </contrib-group></collab></contrib>
          <contrib><name><surname>Third</surname></name></contrib>
        </contrib-group></collab></contrib>
        <contrib><name><surname>Outside</surname></name></contrib>
        """,
        '<aff id="a">Observatory A</aff><aff id="b">Observatory B</aff>',
    )
    assert names(authors) == [
        ("", "OGLE"),
        ("First", "OGLE"),
        ("", "MOA"),
        ("Second", "MOA"),
        ("Third", "OGLE"),
        ("Outside", None),
    ]
    assert authors[1]["aff"] == ["Observatory A"]
    second = authors[3]
    assert second["aff"] == ["Observatory B"]
    assert second["rid"] == "author2"
    assert second["corresp"]
    assert second["orcid"] == "0000-0002-1825-0097"
    assert second["email"] == "second@example.org"
    assert not authors[4]["aff"]


@pytest.mark.parametrize("wrapper", ["collab", "collab-name"])
def test_nested_reference_uses_inner_collaboration(wrapper):
    authors = parse_authors(
        f"""
        <contrib id="a"><name><surname>First</surname></name></contrib>
        <contrib><collab>Outer
          <contrib><{wrapper}><institution>R&amp;D</institution>
            <contrib-group><contrib rid="a"/></contrib-group>
          </{wrapper}></contrib>
        </collab></contrib>
        """
    )
    assert names(authors) == [("First", "R&D"), ("", "Outer"), ("", "R&D")]


def test_directly_nested_collaborations():
    xml = b"""
        <article><front>
          <journal-meta><journal-title>Journal</journal-title></journal-meta>
          <article-meta>
            <title-group><article-title>Nested collaborations</article-title></title-group>
            <contrib-group>
              <contrib><collab>Outer
                <collab>Inner<contrib><name><surname>One</surname></name></contrib></collab>
                <contrib><name><surname>Two</surname></name></contrib>
              </collab></contrib>
            </contrib-group>
            <pub-date><year>2026</year></pub-date>
          </article-meta>
        </front></article>
    """
    parsed = JATSParser().parse(xml)
    ads_schema_validator().validate(parsed)
    assert [author["name"] for author in parsed["authors"]] == [
        {"collab": "Outer"},
        {"collab": "Inner"},
        {"surname": "One", "collab": "Inner"},
        {"surname": "Two", "collab": "Outer"},
    ]


def test_nested_affiliation_belongs_to_the_referencing_member():
    authors = parse_authors(
        """
        <contrib><collab>Outer
          <contrib><collab>Inner <italic>Survey</italic><xref ref-type="fn" rid="f">*</xref>
            <address>Office</address>
            <contrib-group>
              <contrib><name><surname>One</surname></name><xref ref-type="aff" rid="a"/></contrib>
              <contrib><name><surname>Two</surname></name></contrib>
              <aff id="a"><institution>Observatory</institution></aff>
            </contrib-group>
          </collab></contrib>
        </collab></contrib>
        """
    )
    assert names(authors) == [
        ("", "Outer"),
        ("", "Inner Survey"),
        ("One", "Inner Survey"),
        ("Two", "Inner Survey"),
    ]
    assert [author["aff"] for author in authors] == [[], ["Office"], ["Observatory"], []]
