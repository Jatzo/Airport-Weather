"""The only file that talks to the internet."""

import requests

METAR_URL = "https://aviationweather.gov/api/data/metar"


class WeatherError(Exception):
    pass


def fetch_metar(icao):
    """Return the latest METAR for one airport as a dictionary."""
    try:
        response = requests.get(
            METAR_URL,
            params={"ids": icao, "format": "json"},
            timeout=10,  # seconds
        )
    # Timeout goes first: a connect timeout counts as a ConnectionError too.
    except requests.Timeout:
        raise WeatherError("The weather service took too long to answer. Try again in a minute.")
    except requests.ConnectionError:
        raise WeatherError("Could not reach the weather service. Check your internet connection.")
    except requests.RequestException:
        raise WeatherError("The request to the weather service failed. Try again.")

    no_report_message = f"No weather report found for {icao}. Check the code, or try a larger airport."

    # The service sends 204 when it has no report for that code.
    if response.status_code == 204:
        raise WeatherError(no_report_message)

    # The status is checked before the body, because an error page is not a report.
    if not response.ok:
        raise WeatherError(f"The weather service had a problem (status {response.status_code}). Try again later.")

    if response.text.strip() == "":
        raise WeatherError(no_report_message)

    try:
        reports = response.json()
    except ValueError:
        raise WeatherError("The weather service sent something unreadable. Try again later.")

    if not isinstance(reports, list) or len(reports) == 0:
        raise WeatherError(no_report_message)

    return reports[0]
