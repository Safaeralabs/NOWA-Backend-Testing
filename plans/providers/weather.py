import requests
import logging
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


class WeatherProvider:
    """Wrapper for OpenWeather API with caching"""
    
    def __init__(self):
        self.api_key = settings.OPENWEATHER_API_KEY
        self.base_url = "https://api.openweathermap.org/data/2.5"
    
    def get_weather(self, lat, lng):
        """Get current weather for coordinates"""
        lat_tile = round(lat, 2)
        lng_tile = round(lng, 2)
        cache_key = f"weather:{lat_tile}:{lng_tile}"
        
        cached = cache.get(cache_key)
        if cached:
            logger.debug("Weather cache hit")
            return cached
        
        if not self.api_key:
            logger.warning("OpenWeather API key not configured, using fallback")
            return self._fallback_weather()
        
        url = f"{self.base_url}/weather"
        params = {
            'lat': lat,
            'lon': lng,
            'appid': self.api_key,
            'units': 'metric'
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            result = self._parse_weather(data)
            cache.set(cache_key, result, timeout=20 * 60)
            
            return result
            
        except Exception as e:
            logger.error(f"Weather API error: {e}")
            return self._fallback_weather()
    
    def get_weather_by_city(self, city_name):
        """Get weather by city name"""
        if not city_name:
            return self._fallback_weather()
        
        cache_key = f"weather:city:{city_name.lower()}"
        
        cached = cache.get(cache_key)
        if cached:
            return cached
        
        if not self.api_key:
            return self._fallback_weather()
        
        url = f"{self.base_url}/weather"
        params = {
            'q': city_name,
            'appid': self.api_key,
            'units': 'metric'
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            result = self._parse_weather(data)
            cache.set(cache_key, result, timeout=20 * 60)
            
            return result
            
        except Exception as e:
            logger.error(f"Weather API error: {e}")
            return self._fallback_weather()
    
    def _parse_weather(self, data):
        """Parse OpenWeather response"""
        main = data.get('main', {})
        weather = data.get('weather', [{}])[0]
        
        temp = main.get('temp', 20)
        condition = weather.get('main', '').lower()
        description = weather.get('description', '')
        
        is_rain = condition in ['rain', 'drizzle', 'thunderstorm']
        is_snow = condition == 'snow'
        is_extreme_heat = temp > 35
        is_extreme_cold = temp < -5
        is_clear = condition in ['clear', 'clouds']
        
        return {
            'temperature': temp,
            'feels_like': main.get('feels_like', temp),
            'condition': condition,
            'description': description,
            'humidity': main.get('humidity', 50),
            'wind_speed': data.get('wind', {}).get('speed', 0),
            'is_rain': is_rain,
            'is_snow': is_snow,
            'is_extreme_heat': is_extreme_heat,
            'is_extreme_cold': is_extreme_cold,
            'is_clear': is_clear,
            'is_bad_weather': is_rain or is_snow or is_extreme_heat or is_extreme_cold,
            'timestamp': data.get('dt')
        }
    
    def _fallback_weather(self):
        """Fallback weather when API fails"""
        logger.warning("Using fallback weather data")
        return {
            'temperature': 20,
            'feels_like': 20,
            'condition': 'unknown',
            'description': 'Weather data unavailable',
            'humidity': 50,
            'wind_speed': 0,
            'is_rain': False,
            'is_snow': False,
            'is_extreme_heat': False,
            'is_extreme_cold': False,
            'is_clear': True,
            'is_bad_weather': False,
            'timestamp': None
        }