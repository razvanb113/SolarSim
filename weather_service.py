import requests
from typing import Dict, Any, Tuple, Optional

# Weather Service module for fetching solar radiation and temperature data
# Uses the free Open-Meteo APIs (Geocoding and Weather Forecast)

GEO_API_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"

def get_coordinates(city_name: str) -> Optional[Dict[str, Any]]:
    """
    Resolves a city name to geographical coordinates using Open-Meteo Geocoding API.
    Returns a dictionary with lat, lon, name, and country, or None if not found.
    """
    params = {
        "name": city_name,
        "count": 1,
        "language": "en",
        "format": "json"
    }
    
    try:
        response = requests.get(GEO_API_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        results = data.get("results")
        if not results:
            return None
            
        location = results[0]
        return {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "name": location["name"],
            "country": location.get("country", "Unknown"),
            "timezone": location.get("timezone", "UTC")
        }
    except Exception as e:
        print(f"[Error] Failed to fetch coordinates for {city_name}: {e}")
        return None

def fetch_solar_and_weather_data(latitude: float, longitude: float, timezone: str = "auto") -> Optional[Dict[str, Any]]:
    """
    Fetches hourly solar radiation, temperature, and cloud cover data for the next 7 days.
    Uses Open-Meteo Weather Forecast API.
    """
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,cloud_cover,shortwave_radiation,direct_radiation,diffuse_radiation",
        "timezone": timezone,
        "forecast_days": 7
    }
    
    try:
        response = requests.get(FORECAST_API_URL, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"[Error] Failed to fetch weather data: {e}")
        return None
