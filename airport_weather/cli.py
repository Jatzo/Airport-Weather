"""The command line: read the code, get the report, print it."""

import argparse
import sys

from airport_weather.fetch import WeatherError
from airport_weather.report import get_report


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m airport_weather",
        description="Print the current weather at an airport in plain English.",
    )
    parser.add_argument("icao", help="four-letter airport code, for example EGLL")
    args = parser.parse_args(argv)

    try:
        report = get_report(args.icao)
    except WeatherError as error:
        print(error, file=sys.stderr)
        return 1

    # Some airport names contain letters a Windows console or file cannot show.
    # Those letters print as "?" instead of raising an error.
    sys.stdout.reconfigure(errors="replace")
    print(report)
    return 0
