"""Gets the finished report text for an airport code, or raises one kind of error."""

from airport_weather.describe import describe_report
from airport_weather.fetch import WeatherError, fetch_metar
from airport_weather.parse import parse_metar


def get_report(typed_code):
    code = typed_code.upper()

    # Check before any request, so a typo never costs a network call.
    if len(code) != 4 or not code.isascii() or not code.isalpha():
        raise WeatherError(f"'{typed_code}' is not an airport code. Use four letters, for example EGLL.")

    data = fetch_metar(code)

    # The report comes from a service we do not control, so an odd shape
    # should end in one friendly error, not a traceback.
    try:
        return describe_report(parse_metar(data))
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        raise WeatherError("The weather service sent a report this tool cannot read.")
