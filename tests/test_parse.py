"""Tests for fetch.py and parse.py. No test here touches the network."""

import json
from pathlib import Path

import pytest
import requests

from airport_weather import fetch
from airport_weather.fetch import WeatherError, fetch_metar
from airport_weather.parse import parse_metar

FIXTURES = Path(__file__).parent / "fixtures"


def load_report(name):
    with open(FIXTURES / f"{name}.json") as file:
        return json.load(file)[0]


class FakeResponse:
    """Stands in for the object requests.get returns."""

    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code
        self.ok = status_code < 400

    def json(self):
        return json.loads(self.text)


def answer_with(monkeypatch, response):
    monkeypatch.setattr(fetch.requests, "get", lambda *args, **kwargs: response)


# parse.py


def test_the_basic_values_are_read_from_a_real_report():
    weather = parse_metar(load_report("egll"))

    assert weather.icao == "EGLL"
    assert weather.temperature_c == 11
    assert weather.dew_point_c == 9
    assert weather.wind_direction == 30
    assert weather.wind_speed_kt == 7
    assert weather.wind_gust_kt is None


def test_a_variable_wind_keeps_the_word_vrb():
    weather = parse_metar(load_report("egph"))

    assert weather.wind_direction == "VRB"


def test_gusts_are_read_when_the_report_has_them():
    weather = parse_metar(load_report("kbos"))

    assert weather.wind_speed_kt == 13
    assert weather.wind_gust_kt == 20


def test_a_visibility_with_a_plus_is_a_minimum():
    weather = parse_metar(load_report("kjfk"))

    assert weather.visibility_miles == 10
    assert weather.visibility_is_minimum is True


def test_a_visibility_number_is_not_a_minimum():
    weather = parse_metar(load_report("bikf"))

    assert weather.visibility_miles == 2.49
    assert weather.visibility_is_minimum is False


def test_clear_skies_give_an_empty_cloud_list():
    weather = parse_metar(load_report("kden"))

    assert weather.clouds == []


def test_cloud_layers_keep_their_order_and_height():
    weather = parse_metar(load_report("egll"))

    assert weather.clouds == [
        {"cover": "FEW", "base": 1800},
        {"cover": "SCT", "base": 3000},
        {"cover": "BKN", "base": 3900},
    ]


@pytest.mark.parametrize(
    "key, field",
    [
        ("temp", "temperature_c"),
        ("dewp", "dew_point_c"),
        ("wdir", "wind_direction"),
        ("wspd", "wind_speed_kt"),
        ("visib", "visibility_miles"),
    ],
)
@pytest.mark.parametrize("how", ["null", "left out"])
def test_a_blank_reading_becomes_none_instead_of_crashing(key, field, how):
    # The service leaves a key out when it has no value, so both shapes matter.
    report = load_report("egll")
    if how == "null":
        report[key] = None
    else:
        del report[key]

    weather = parse_metar(report)

    assert getattr(weather, field) is None


def test_a_missing_cloud_list_becomes_none():
    report = load_report("egll")
    del report["clouds"]

    assert parse_metar(report).clouds is None


# fetch.py


def test_a_report_is_returned_when_the_service_answers(monkeypatch):
    answer_with(monkeypatch, FakeResponse(json.dumps([{"icaoId": "EGLL"}])))

    assert fetch_metar("EGLL") == {"icaoId": "EGLL"}


def test_a_204_answer_means_no_report_is_available(monkeypatch):
    answer_with(monkeypatch, FakeResponse("", 204))

    with pytest.raises(WeatherError, match="No weather report found for XXXX"):
        fetch_metar("XXXX")


@pytest.mark.parametrize("body", ["", "  \n", "[]"])
def test_a_blank_or_empty_answer_means_no_report_is_available(monkeypatch, body):
    answer_with(monkeypatch, FakeResponse(body))

    with pytest.raises(WeatherError, match="No weather report found"):
        fetch_metar("EGLL")


@pytest.mark.parametrize("status, body", [(429, "Too many requests"), (503, "<html>down</html>"), (500, "")])
def test_an_error_status_gives_a_friendly_error(monkeypatch, status, body):
    answer_with(monkeypatch, FakeResponse(body, status))

    with pytest.raises(WeatherError, match=f"status {status}"):
        fetch_metar("EGLL")


def test_an_answer_that_is_not_json_gives_a_friendly_error(monkeypatch):
    answer_with(monkeypatch, FakeResponse("<html>maintenance</html>"))

    with pytest.raises(WeatherError, match="unreadable"):
        fetch_metar("EGLL")


def test_no_network_gives_a_friendly_error(monkeypatch):
    def no_network(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(fetch.requests, "get", no_network)

    with pytest.raises(WeatherError, match="internet connection"):
        fetch_metar("EGLL")


def test_a_timeout_is_not_mistaken_for_no_network(monkeypatch):
    # ConnectTimeout is both a Timeout and a ConnectionError, so it goes
    # wrong if the two except blocks are in the wrong order.
    def too_slow(*args, **kwargs):
        raise requests.ConnectTimeout()

    monkeypatch.setattr(fetch.requests, "get", too_slow)

    with pytest.raises(WeatherError, match="too long"):
        fetch_metar("EGLL")


def test_any_other_request_problem_gives_a_friendly_error(monkeypatch):
    def too_many_redirects(*args, **kwargs):
        raise requests.TooManyRedirects()

    monkeypatch.setattr(fetch.requests, "get", too_many_redirects)

    with pytest.raises(WeatherError, match="request to the weather service failed"):
        fetch_metar("EGLL")
