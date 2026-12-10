"""Tests for describe.py, report.py and the command line. No test here touches the network."""

import io
import json
import sys
from pathlib import Path

import pytest

from airport_weather import cli
from airport_weather.describe import (
    compass_name,
    describe_clouds,
    describe_report,
    describe_temperature,
    describe_visibility,
    describe_wind,
)
from airport_weather.fetch import WeatherError
from airport_weather.parse import parse_metar
from airport_weather.report import get_report

FIXTURES = Path(__file__).parent / "fixtures"


def load_report(name):
    with open(FIXTURES / f"{name}.json") as file:
        return json.load(file)[0]


def load_weather(fixture, **changes):
    """Load a saved response, change the named readings, and parse it."""
    report = load_report(fixture)
    report.update(changes)
    return parse_metar(report)


# wind


def test_a_wind_is_described_with_a_compass_name_and_speed():
    assert describe_wind(load_weather("egll")) == "Wind from the north-northeast at 7 knots."


def test_a_gusting_wind_says_how_hard_it_gusts():
    assert describe_wind(load_weather("kbos")) == "Wind from the northwest at 13 knots, gusting 20."


def test_a_variable_wind_has_no_direction_in_the_sentence():
    assert describe_wind(load_weather("egph")) == "Wind variable at 2 knots."


def test_no_wind_is_called_calm():
    assert describe_wind(load_weather("edited_calm")) == "Wind calm."


def test_a_missing_wind_speed_says_so():
    assert describe_wind(load_weather("egll", wspd=None)) == "Wind not reported."


def test_a_missing_wind_direction_still_gives_the_speed():
    assert describe_wind(load_weather("egll", wdir=None)) == "Wind at 7 knots."


def test_360_degrees_comes_back_round_to_north():
    assert compass_name(360) == "north"
    assert compass_name(247) == "west-southwest"


# temperature


def test_temperature_and_dew_point_are_shown_in_celsius():
    assert describe_temperature(load_weather("egll")) == "Temperature 11 C, dew point 9 C."


def test_a_missing_dew_point_leaves_the_temperature_alone():
    assert describe_temperature(load_weather("egll", dewp=None)) == "Temperature 11 C."


def test_a_missing_temperature_says_so():
    assert describe_temperature(load_weather("egll", temp=None)) == "Temperature not reported."


# visibility


def test_a_minimum_visibility_says_or_more():
    # 10 statute miles is 16.09 km.
    assert describe_visibility(load_weather("kjfk")) == "Visibility 16 km or more."


def test_a_low_visibility_keeps_a_decimal_place():
    # 2.49 statute miles is 4.0 km.
    assert describe_visibility(load_weather("bikf")) == "Visibility 4.0 km."


def test_a_missing_visibility_says_so():
    assert describe_visibility(load_weather("egll", visib=None)) == "Visibility not reported."


# cloud


def test_each_cloud_layer_gets_its_own_sentence():
    assert describe_clouds(load_weather("egll")) == [
        "Few clouds at 1,800 ft.",
        "Scattered cloud at 3,000 ft.",
        "Broken cloud at 3,900 ft.",
    ]


def test_clear_skies_and_cavok_are_both_described_as_clear():
    assert describe_clouds(load_weather("kden")) == ["Clear skies."]
    assert describe_clouds(load_weather("egph")) == ["Clear skies."]


def test_a_missing_cloud_list_says_so():
    assert describe_clouds(load_weather("egll", clouds=None)) == ["No cloud reported."]


def test_a_cloud_layer_with_no_height_says_so():
    layers = [{"cover": "BKN", "base": None}]
    assert describe_clouds(load_weather("egll", clouds=layers)) == ["Broken cloud (height not reported)."]


def test_a_cloud_layer_with_the_height_left_out_says_so():
    layers = [{"cover": "BKN"}]
    assert describe_clouds(load_weather("egll", clouds=layers)) == ["Broken cloud (height not reported)."]


def test_a_clear_sky_code_inside_the_cloud_list_is_described_as_clear():
    layers = [{"cover": "CLR", "base": None}]
    assert describe_clouds(load_weather("egll", clouds=layers)) == ["Clear skies."]


def test_a_cloud_code_we_do_not_know_is_shown_as_it_arrived():
    layers = [{"cover": "OVX", "base": 200}]
    assert describe_clouds(load_weather("egll", clouds=layers)) == ["OVX cloud at 200 ft."]


# the whole report


def test_the_report_starts_with_the_airport_name_and_code():
    first_line = describe_report(load_weather("egll")).splitlines()[0]
    assert first_line == "London/Heathrow Intl, EN, GB (EGLL)"


def test_the_report_still_has_a_heading_without_a_name():
    first_line = describe_report(load_weather("egll", name=None)).splitlines()[0]
    assert first_line == "EGLL"


# report.py: from the code the user typed to the report text, or one kind of error


def fetch_gives(monkeypatch, data):
    # Patched by name because the tests below have a variable called report.
    monkeypatch.setattr("airport_weather.report.fetch_metar", lambda code: data)


def test_the_code_is_changed_to_capitals_before_the_request(monkeypatch):
    asked_for = []

    def fake_fetch(code):
        asked_for.append(code)
        return load_report("egll")

    monkeypatch.setattr("airport_weather.report.fetch_metar", fake_fetch)

    text = get_report("egll")

    assert asked_for == ["EGLL"]
    assert text.splitlines()[0] == "London/Heathrow Intl, EN, GB (EGLL)"


@pytest.mark.parametrize("typed", ["XXXX1", "AB", "12345", "EGL1", "ÉGLL"])
def test_a_bad_code_is_refused_before_any_request(monkeypatch, typed):
    def should_not_run(code):
        raise AssertionError("fetch_metar was called for a bad code")

    monkeypatch.setattr("airport_weather.report.fetch_metar", should_not_run)

    with pytest.raises(WeatherError, match="not an airport code") as problem:
        get_report(typed)

    assert typed in str(problem.value)


def test_a_fetch_problem_comes_through_as_it_was(monkeypatch):
    def no_report(code):
        raise WeatherError("No weather report found for EGLL.")

    monkeypatch.setattr("airport_weather.report.fetch_metar", no_report)

    with pytest.raises(WeatherError, match="No weather report found for EGLL."):
        get_report("EGLL")


@pytest.mark.parametrize("not_a_report", [None, 5, [], {}])
def test_something_that_is_not_a_report_gives_one_friendly_error(monkeypatch, not_a_report):
    fetch_gives(monkeypatch, not_a_report)

    with pytest.raises(WeatherError, match="report this tool cannot read"):
        get_report("EGLL")


@pytest.mark.parametrize("odd_value", [{"wdir": "abc"}, {"temp": "warm"}, {"clouds": "not a list"}])
def test_a_reading_of_the_wrong_kind_gives_one_friendly_error(monkeypatch, odd_value):
    data = load_report("egll")
    data.update(odd_value)
    fetch_gives(monkeypatch, data)

    with pytest.raises(WeatherError, match="report this tool cannot read"):
        get_report("EGLL")


# command line


def test_the_command_line_prints_the_report_for_a_lowercase_code(monkeypatch, capsys):
    fetch_gives(monkeypatch, load_report("egll"))

    assert cli.main(["egll"]) == 0
    assert "Wind from the north-northeast" in capsys.readouterr().out


def test_a_problem_prints_one_line_and_exits_non_zero(monkeypatch, capsys):
    def goes_wrong(typed_code):
        raise WeatherError("No weather report found for EGLL.")

    monkeypatch.setattr(cli, "get_report", goes_wrong)

    assert cli.main(["EGLL"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "No weather report found for EGLL.\n"


def test_an_airport_name_the_output_cannot_show_does_not_crash(monkeypatch):
    # Ankara's name has a letter that the Windows cp1252 encoding cannot show.
    monkeypatch.setattr(cli, "get_report", lambda typed_code: "Ankara/Esenboğa Intl, AN, TR (LTAC)")
    raw_output = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw_output, encoding="cp1252"))

    assert cli.main(["LTAC"]) == 0
    sys.stdout.flush()
    assert b"Esenbo?a" in raw_output.getvalue()
