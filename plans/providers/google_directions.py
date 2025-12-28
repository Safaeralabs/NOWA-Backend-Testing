import requests
import logging
from django.conf import settings
from django.core.cache import cache
from math import radians, sin, cos, sqrt, atan2

logger = logging.getLogger(__name__)


class GoogleDirectionsProvider:
    """Wrapper for Google Directions API with caching"""
    
    def __init__(self):
        self.api_key = settings.GOOGLE_DIRECTIONS_API_KEY
        self.base_url = "https://maps.googleapis.com/maps/api/directions/json"
    
    def get_directions(
        self,
        origin,
        destination,
        mode='walking',
        departure_time=None
    ):
        """Get directions between two points"""
        cache_key = self._build_cache_key(origin, destination, mode, departure_time)
        
        cached = cache.get(cache_key)
        if cached:
            logger.debug(f"Cache hit for directions: {mode}")
            return cached
        
        if not self.api_key:
            logger.warning("Google Directions API key not configured, using fallback")
            return self._fallback_estimate(origin, destination, mode)
        
        params = {
            'key': self.api_key,
            'origin': f"{origin[0]},{origin[1]}",
            'destination': f"{destination[0]},{destination[1]}",
            'mode': self._map_mode(mode)
        }
        
        if departure_time and mode == 'driving':
            timestamp = int(departure_time.timestamp())
            params['departure_time'] = timestamp
        
        try:
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') != 'OK':
                logger.warning(f"Directions API returned status: {data.get('status')}")
                return self._fallback_estimate(origin, destination, mode)
            
            result = self._parse_result(data, mode)
            cache.set(cache_key, result, timeout=3600)
            
            return result
            
        except Exception as e:
            logger.error(f"Directions API error: {e}")
            return self._fallback_estimate(origin, destination, mode)
    
    def _parse_result(self, data, mode):
        """Parse Directions API response"""
        if not data.get('routes'):
            return {'duration_sec': 0, 'distance_m': 0, 'polyline': ''}
        
        route = data['routes'][0]
        leg = route['legs'][0]
        
        result = {
            'duration_sec': leg['duration']['value'],
            'distance_m': leg['distance']['value'],
            'polyline': route.get('overview_polyline', {}).get('points', '')
        }
        
        if mode == 'driving' and 'duration_in_traffic' in leg:
            result['traffic_duration_sec'] = leg['duration_in_traffic']['value']
        
        return result
    
    def _map_mode(self, mode):
        """Map mode names to Google API modes"""
        mapping = {
            'walk': 'walking',
            'bike': 'bicycling',
            'drive': 'driving',
            'transit': 'transit'
        }
        return mapping.get(mode, 'walking')
    
    def _fallback_estimate(self, origin, destination, mode):
        """Fallback straight-line distance estimate"""
        lat1, lng1 = radians(origin[0]), radians(origin[1])
        lat2, lng2 = radians(destination[0]), radians(destination[1])
        
        dlat = lat2 - lat1
        dlng = lng2 - lng1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        
        distance_m = 6371000 * c
        
        speed_map = {
            'walk': 1.4,
            'bike': 4.2,
            'drive': 11.1,
            'transit': 8.3
        }
        
        speed = speed_map.get(mode, 1.4)
        duration_sec = int(distance_m / speed)
        
        logger.warning(f"Using fallback estimate: {distance_m}m, {duration_sec}s")
        
        return {
            'duration_sec': duration_sec,
            'distance_m': int(distance_m),
            'polyline': '',
            'estimated': True
        }
    
    def _build_cache_key(self, origin, destination, mode, departure_time):
        """Build cache key with tile-based rounding"""
        origin_key = f"{round(origin[0], 3)}:{round(origin[1], 3)}"
        dest_key = f"{round(destination[0], 3)}:{round(destination[1], 3)}"
        
        if departure_time and mode == 'driving':
            hour_bucket = departure_time.strftime('%Y%m%d%H')
            return f"directions:{origin_key}:{dest_key}:{mode}:{hour_bucket}"
        
        return f"directions:{origin_key}:{dest_key}:{mode}"