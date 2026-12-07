from app.transformers.dwds.dwds_transformer import DwdsXmlTransformer

XML = """<?xml-model href="schema.rnc" type="application/relax-ng-compact-syntax"?>
<DWDS xmlns="http://www.dwds.de/ns/1.0">
  <Artikel xml:id="E_1">
    <Formangabe><Schreibung>Ab<?editor note?>end</Schreibung></Formangabe>
  </Artikel>
</DWDS>
"""


def test_processing_instructions_are_removed(tmp_path):
    path = tmp_path / "entry.xml"
    path.write_text(XML, encoding="utf-8")

    result = DwdsXmlTransformer().transform(path)

    assert result["headword"]["lemma"] == "Abend"
    assert result["meta"]["sourceId"] == "E_1"
