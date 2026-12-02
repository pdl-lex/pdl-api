from app.models.entry import Entry


def test_parse_simple_bdo(bdo_simple_xml_path, bdo_transformer, bdo_simple_json):
    result = bdo_transformer.transform(bdo_simple_xml_path)
    assert result == bdo_simple_json


def test_bdo_output_is_valid_entry(bdo_simple_xml_path, bdo_transformer):
    result = bdo_transformer.transform(bdo_simple_xml_path)
    Entry.model_validate({**result, "lexId": "bdo:simple_entry"})
