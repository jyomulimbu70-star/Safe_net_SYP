"""Fetch expected rainfall from OpenWeatherMap (free plan). Uses only the standard library."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://api.openweathermap.org/data/2.5"


class WeatherError(Exception):
    """Raised with a message that is safe to show to the user (it never contains the API key)."""

    def __init__(self, message, fatal=False):
        super().__init__(message)
        self.fatal = fatal  # True = trying other villages would fail the same way


def _get(endpoint, params):
    url = f"{BASE_URL}/{endpoint}?{urlencode(params)}"
    request = Request(url, headers={"User-Agent": "SafeNetNepal/1.0"})
    try:
        with urlopen(request, timeout=8) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as e:  # must come before URLError (it is a subclass)
        if e.code == 401:
            raise WeatherError("OpenWeatherMap rejected the API key. A brand-new key can take up to "
                               "a couple of hours to start working.", fatal=True) from None
        if e.code == 429:
            raise WeatherError("OpenWeatherMap rate limit reached. Try again in a minute.", fatal=True) from None
        raise WeatherError(f"OpenWeatherMap returned an error (HTTP {e.code}).") from None
    except (URLError, TimeoutError, OSError):
        raise WeatherError("Could not reach OpenWeatherMap. Check the internet connection.", fatal=True) from None
    except ValueError:
        raise WeatherError("OpenWeatherMap sent an answer that could not be read.") from None


def fetch_rainfall(lat, lon, api_key):
    """Return {"rain_1h": mm falling now, "rain_24h": mm expected over the next 24 hours}."""
    if not api_key or api_key == "your-key-here":
        raise WeatherError("No OpenWeatherMap API key is set. Put OPENWEATHER_API_KEY=... in backend/.env "
                           "and restart the server.", fatal=True)
    params = {"lat": lat, "lon": lon, "appid": api_key, "units": "metric"}
    current = _get("weather", params)
    forecast = _get("forecast", {**params, "cnt": 8})  # 8 slots x 3 hours = 24 hours
    try:
        rain_1h = float((current.get("rain") or {}).get("1h", 0) or 0)
        slots = (forecast.get("list") or [])[:8]
        total = sum(float((slot.get("rain") or {}).get("3h", 0) or 0) for slot in slots)
    except (TypeError, ValueError, AttributeError):
        raise WeatherError("OpenWeatherMap sent an answer that could not be read.") from None
    return {"rain_1h": rain_1h, "rain_24h": max(total, rain_1h)}
