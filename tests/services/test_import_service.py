from app.services.import_service import flatten_senses


def test_flatten_senses_lists_nested_senses_depth_first():
    senses = [
        {
            "label": "1",
            "senses": [{"label": "1a", "senses": [{"label": "1a1", "senses": []}]}],
        },
        {"label": "2", "senses": []},
    ]

    assert flatten_senses(senses) == [
        {"label": "1"},
        {"label": "1a"},
        {"label": "1a1"},
        {"label": "2"},
    ]
