import requests
import hashlib
import logging
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


class GooglePlacesProvider:
    """Wrapper for Google Places API with intelligent caching"""
    
    def __init__(self):
        self.api_key = settings.GOOGLE_PLACES_API_KEY
        self.base_url = "https://maps.googleapis.com/maps/api/place"
        self._cache = {}  # READY AGREGADO - Cache en memoria
    
    def search_nearby(self, lat, lng, radius=3000, place_type=None):
        """Search for places near coordinates"""
        cache_key = self._build_cache_key('nearby', {
            'lat': str(lat),
            'lng': str(lng),
            'radius': str(radius),
            'type': str(place_type)
        })
        
        if cache_key in self._cache:
            logger.info(f"READY Cache HIT for nearby search")
            return self._cache[cache_key]
        
        params = {
            'location': f'{lat},{lng}',
            'radius': radius,
            'key': self.api_key
        }
        
        if place_type:
            params['type'] = place_type
        
        try:
            response = requests.get(
                f'{self.base_url}/nearbysearch/json',
                params=params,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            if data['status'] == 'OK':
                results = data['results']
                
                # READY Enriquecer con photo_reference
                enriched_results = []
                photos_found = 0
                
                for place in results:
                    # READY Extraer photo_reference
                    photo_ref = None
                    if 'photos' in place and len(place['photos']) > 0:
                        photo_ref = place['photos'][0].get('photo_reference')
                        photos_found += 1
                        logger.info(f"Photo found for {place.get('name', 'Unknown')}: {photo_ref[:50]}...")
                    
                    enriched_place = {
                        'place_id': place['place_id'],
                        'name': place['name'],
                        'lat': place['geometry']['location']['lat'],
                        'lng': place['geometry']['location']['lng'],
                        'rating': place.get('rating'),
                        'user_ratings_total': place.get('user_ratings_total', 0),
                        'price_level': place.get('price_level'),
                        'types': place.get('types', []),
                        'vicinity': place.get('vicinity', ''),
                        'photo_reference': photo_ref,  # READY AGREGADO
                    }
                    
                    enriched_results.append(enriched_place)
                
                self._cache[cache_key] = enriched_results
                logger.info(f"Found {len(enriched_results)} places near ({lat}, {lng})")
                logger.info(f"Places with photos: {photos_found}/{len(enriched_results)}")
                
                return enriched_results
            else:
                logger.warning(f"Places API returned status: {data['status']}")
                return []
        
        except Exception as e:
            logger.error(f"Google Places nearby search error: {e}")
            return []

    def search_places(
        self,
        location=None,
        city_name=None,
        category='restaurant',
        radius_km=5.0,
        budget=None,
        open_now=False,
        exclude_place_ids=None
    ):
        """Search for places by category"""
        exclude_place_ids = exclude_place_ids or []
        
        cache_key = self._build_cache_key(
            location=location,
            city_name=city_name,
            category=category,
            radius_km=radius_km,
            budget=budget,
            open_now=open_now
        )
        
        cached = cache.get(cache_key)
        if cached:
            logger.info(f"Cache hit for places: {category}")
            results = cached
        else:
            if location:
                results = self._nearby_search(location, category, radius_km, open_now)
            elif city_name:
                results = self._text_search(city_name, category, open_now)
            else:
                return []
            
            cache.set(cache_key, results, timeout=6 * 3600)
            logger.info(f"Cached {len(results)} places for {category}")
        
        if budget:
            results = self._filter_by_budget(results, budget)
        
        if exclude_place_ids:
            results = [r for r in results if r['place_id'] not in exclude_place_ids]
        
        return results
    
    def _nearby_search(self, location, category, radius_km, open_now):
        """Google Places Nearby Search"""
        if not self.api_key:
            logger.warning("Google Places API key not configured")
            return self._mock_places(location, category)
        
        lat, lng = location
        radius_m = int(radius_km * 1000)
        
        url = f"{self.base_url}/nearbysearch/json"
        params = {
            'key': self.api_key,
            'location': f"{lat},{lng}",
            'radius': radius_m,
            'type': self._map_category_to_type(category)
        }
        
        if open_now:
            params['opennow'] = 'true'
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') != 'OK':
                logger.warning(f"Places API returned status: {data.get('status')}")
                return self._mock_places(location, category)
            
            return self._parse_results(data.get('results', []), category)
            
        except Exception as e:
            logger.error(f"Places API error: {e}")
            return self._mock_places(location, category)
    
    def _text_search(self, city_name, category, open_now):
        """Google Places Text Search"""
        if not self.api_key:
            return self._mock_places((52.52, 13.40), category)
        
        query = f"{category} in {city_name}"
        
        url = f"{self.base_url}/textsearch/json"
        params = {
            'key': self.api_key,
            'query': query
        }
        
        if open_now:
            params['opennow'] = 'true'
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') != 'OK':
                logger.warning(f"Places API returned status: {data.get('status')}")
                return self._mock_places((52.52, 13.40), category)
            
            return self._parse_results(data.get('results', []), category)
            
        except Exception as e:
            logger.error(f"Places API error: {e}")
            return self._mock_places((52.52, 13.40), category)
    
    def _parse_results(self, results, category):
        """Parse Google Places API results"""
        parsed = []
        photos_found = 0
        
        for place in results[:50]:
            # READY Extraer photo_reference
            photo_ref = None
            if 'photos' in place and len(place['photos']) > 0:
                photo_ref = place['photos'][0].get('photo_reference')
                photos_found += 1
            
            parsed.append({
                'place_id': place.get('place_id'),
                'name': place.get('name'),
                'lat': place['geometry']['location']['lat'],
                'lng': place['geometry']['location']['lng'],
                'category': category,
                'rating': place.get('rating'),
                'price_level': place.get('price_level'),
                'is_indoor': self._guess_indoor(place.get('types', []), category),
                'opening_hours': place.get('opening_hours', {}),
                'vicinity': place.get('vicinity', ''),
                'types': place.get('types', []),
                'photo_reference': photo_ref,  # READY AGREGADO
            })
        
        logger.info(f"Parsed {photos_found}/{len(parsed)} places with photos for category: {category}")
        
        return parsed
    
    def _map_category_to_type(self, category):
        """Map category to Google Place type"""
        mapping = {
            'restaurant': 'restaurant',
            'cafe': 'cafe',
            'bar': 'bar',
            'museum': 'museum',
            'park': 'park',
            'landmark': 'tourist_attraction',
            'viewpoint': 'point_of_interest',
            'dessert': 'bakery',
            'bookstore': 'book_store',
            'activity': 'amusement_park',
            'entertainment': 'movie_theater',
            'cinema': 'movie_theater'
        }
        return mapping.get(category, 'point_of_interest')
    
    def _guess_indoor(self, types, category):
        """Guess if place is indoor"""
        indoor_types = {
            'restaurant', 'cafe', 'bar', 'museum',
            'book_store', 'movie_theater', 'shopping_mall'
        }
        outdoor_types = {'park', 'stadium'}
        
        if any(t in indoor_types for t in types):
            return True
        if any(t in outdoor_types for t in types):
            return False
        
        if category in ['cafe', 'restaurant', 'bar', 'museum', 'bookstore', 'cinema']:
            return True
        if category in ['park', 'viewpoint']:
            return False
        
        return None
    
    def _filter_by_budget(self, results, budget):
        """Filter by price level"""
        budget_map = {
            'cheap': [0, 1],
            'normal': [1, 2],
            'treat_myself': [2, 3, 4]
        }
        
        allowed_levels = budget_map.get(budget, [0, 1, 2, 3, 4])
        
        return [
            r for r in results
            if r.get('price_level') is None or r.get('price_level') in allowed_levels
        ]
    
    def _build_cache_key(self, *args, **kwargs):
        """Build cache key"""
        # Si se pasa un string como primer argumento (para search_nearby)
        if args:
            parts = [str(args[0])]
            if len(args) > 1 and isinstance(args[1], dict):
                parts.extend([f"{k}:{v}" for k, v in sorted(args[1].items())])
            return ':'.join(parts)
        
        # Si se pasan kwargs (para search_places)
        if kwargs.get('location'):
            lat, lng = kwargs['location']
            lat_tile = round(lat, 2)
            lng_tile = round(lng, 2)
            location_key = f"{lat_tile}:{lng_tile}"
        else:
            location_key = str(kwargs.get('city_name') or 'unknown')
        
        parts = [
            'places',
            str(location_key),
            str(kwargs.get('category') or 'all'),
            str(kwargs.get('radius_km') or 5),
            str(kwargs.get('budget') or 'any'),
            str(kwargs.get('open_now') or False)
        ]
        
        return ':'.join(parts)
    
    def _mock_places(self, location, category):
        """Mock places for development without API key"""
        lat, lng = location
        
        mock_data = [
            {
                'place_id': f'mock_{category}_1',
                'name': f'Sample {category.title()} 1',
                'lat': lat + 0.001,
                'lng': lng + 0.001,
                'category': category,
                'rating': 4.5,
                'price_level': 2,
                'is_indoor': True,
                'opening_hours': {'open_now': True},
                'vicinity': 'Mock Street 1',
                'types': [category],
                'photo_reference': None,  # READY AGREGADO
            },
            {
                'place_id': f'mock_{category}_2',
                'name': f'Sample {category.title()} 2',
                'lat': lat + 0.002,
                'lng': lng - 0.001,
                'category': category,
                'rating': 4.2,
                'price_level': 1,
                'is_indoor': True,
                'opening_hours': {'open_now': True},
                'vicinity': 'Mock Street 2',
                'types': [category],
                'photo_reference': None,  # READY AGREGADO
            },
            {
                'place_id': f'mock_{category}_3',
                'name': f'Sample {category.title()} 3',
                'lat': lat - 0.001,
                'lng': lng + 0.002,
                'category': category,
                'rating': 4.7,
                'price_level': 3,
                'is_indoor': False,
                'opening_hours': {'open_now': True},
                'vicinity': 'Mock Street 3',
                'types': [category],
                'photo_reference': None,  # READY AGREGADO
            }
        ]
        
        logger.warning(f"Using mock data for {category} (no API key)")
        return mock_data
    
    def enrich_candidates_with_details(self, candidates, max_to_enrich=10):
        """
        Enrich top candidates with full Place Details if missing opening hours
        
        Args:
            candidates: List of place dicts from Nearby Search
            max_to_enrich: Max number of places to fetch details for (rate limiting)
        
        Returns:
            List of enriched candidates
        """
        enriched_count = 0
        
        for candidate in candidates:
            # Stop if we've enriched enough
            if enriched_count >= max_to_enrich:
                break
            
            # Check if we need full details
            opening_hours = candidate.get('opening_hours', {})
            has_periods = opening_hours.get('periods')
            
            # Only fetch if missing periods but has open_now (partial data)
            if not has_periods and 'open_now' in opening_hours:
                try:
                    logger.info(f"Enriching {candidate.get('name')} with Place Details...")
                    details = self.get_place_details(candidate['place_id'])
                    
                    if details:
                        # Update opening hours with full data
                        if 'opening_hours' in details:
                            candidate['opening_hours'] = details['opening_hours']
                            logger.info(f"  Added opening hours periods")
                        
                        # Update business status
                        if 'business_status' in details:
                            candidate['business_status'] = details['business_status']
                        
                        # Update types (sometimes more complete in details)
                        if 'types' in details:
                            candidate['types'] = details['types']
                        
                        enriched_count += 1
                        
                except Exception as e:
                    logger.warning(f"Failed to enrich {candidate.get('place_id')}: {e}")
                    continue
        
        if enriched_count > 0:
            logger.info(f"Enriched {enriched_count} candidates with full Place Details")
        
        return candidates
    
    def get_place_details(self, place_id):
        """
        Get detailed information for a specific place
        
        Args:
            place_id: Google Place ID
        
        Returns:
            dict: Place details
        """
        url = "https://maps.googleapis.com/maps/api/place/details/json"
        
        params = {
            'place_id': place_id,
            'key': self.api_key,
            'fields': 'opening_hours,business_status,types,formatted_address,international_phone_number,website,url'
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') == 'OK':
                return data.get('result', {})
            else:
                logger.warning(f"Place Details API returned status: {data.get('status')}")
                return None
                
        except requests.RequestException as e:
            logger.error(f"Place Details API error: {e}")
            return None