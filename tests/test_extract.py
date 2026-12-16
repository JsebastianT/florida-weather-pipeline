from unittest.mock import MagicMock

import pytest
import requests

from pipeline import config, extract


def test_build_params_includes_variables():
    params = extract.build_params(config.CITIES[0])

    assert params["latitude"] == config.CITIES[0].latitude
    assert "temperature_2m" in params["hourly"]


def test_fetch_city_returns_json(sample_response):
    session = MagicMock()
    session.get.return_value.json.return_value = sample_response

    assert extract.fetch_city(config.CITIES[0], session) == sample_response


def test_fetch_city_retries_then_fails(monkeypatch):
    monkeypatch.setattr(extract.time, "sleep", lambda _: None)
    session = MagicMock()
    session.get.side_effect = requests.ConnectionError("boom")

    with pytest.raises(extract.ExtractError):
        extract.fetch_city(config.CITIES[0], session)
    assert session.get.call_count == config.MAX_RETRIES
