from app.services.import_service import flatten_senses


def test_flatten_senses_lists_nested_senses_depth_first():
    senses = [
        {"n": "1", "sense": [{"n": "1a", "sense": [{"n": "1a1", "sense": []}]}]},
        {"n": "2", "sense": []},
    ]

    assert flatten_senses(senses) == [{"n": "1"}, {"n": "1a"}, {"n": "1a1"}, {"n": "2"}]
