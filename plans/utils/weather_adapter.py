import logging

logger = logging.getLogger(__name__)


class WeatherAdapter:
    """
    Adapt plans based on current weather conditions
    """
    
    def should_adapt_for_weather(self, weather_snapshot):
        """
        Determine if plan needs weather adaptation
        
        Returns:
            - None: Good weather, no adaptation needed
            - 'rain': Rainy weather adaptations
            - 'extreme_heat': Very hot weather adaptations
            - 'extreme_cold': Very cold weather adaptations
        """
        if not weather_snapshot:
            return None
        
        # Rain check
        if weather_snapshot.get('is_rain') or weather_snapshot.get('is_snow'):
            logger.info("  Rain/snow detected - adaptation needed")
            return 'rain'
        
        # Extreme heat (>30°C)
        temp = weather_snapshot.get('temperature', 20)
        feels_like = weather_snapshot.get('feels_like', temp)
        
        if feels_like > 30:
            logger.info(f"🥵 Extreme heat detected ({feels_like}°C) - adaptation needed")
            return 'extreme_heat'
        
        # Extreme cold (<5°C)
        if feels_like < 5:
            logger.info(f"  Extreme cold detected ({feels_like}°C) - adaptation needed")
            return 'extreme_cold'
        
        return None
    
    def get_weather_recommendations(self, weather_condition):
        """
        Get specific recommendations based on weather
        """
        recommendations = {
            'rain': {
                'prefer_indoor': True,
                'reduce_walking': True,
                'upgrade_transport': True,
                'avoid_outdoor_activities': True,
                'message': '  Rainy weather - keeping you mostly indoors'
            },
            'extreme_heat': {
                'prefer_indoor': True,
                'reduce_walking': True,
                'upgrade_transport': False,
                'avoid_outdoor_activities': False,
                'message': '☀️ Hot day - staying cool indoors when possible'
            },
            'extreme_cold': {
                'prefer_indoor': True,
                'reduce_walking': True,
                'upgrade_transport': True,
                'avoid_outdoor_activities': True,
                'message': '❄️ Cold weather - minimizing outdoor time'
            }
        }
        
        return recommendations.get(weather_condition)
    
    def adapt_transport_for_weather(self, leg, weather_condition):
        """
        Adapt transportation mode based on weather
        
        Returns modified leg data or None if no change needed
        """
        if not weather_condition:
            return None
        
        recommendations = self.get_weather_recommendations(weather_condition)
        
        if not recommendations or not recommendations.get('upgrade_transport'):
            return None
        
        modes = leg.modes_json
        
        # Rain or extreme cold → upgrade walk to drive for distances > 400m
        if leg.recommended_mode == 'walk' and leg.recommended_distance_m > 400:
            if 'drive' in modes:
                logger.info(f" Weather adaptation: Walk → Drive ({weather_condition})")
                return {
                    'recommended_mode': 'drive',
                    'recommended_duration_sec': modes['drive']['duration_sec'],
                    'recommended_distance_m': modes['drive']['distance_m'],
                    'recommended_reason': recommendations['message'],
                }
        
        # Bike → Drive in rain for distances > 800m
        if leg.recommended_mode == 'bike' and leg.recommended_distance_m > 800:
            if weather_condition == 'rain' and 'drive' in modes:
                logger.info(f" Weather adaptation: Bike → Drive (rain)")
                return {
                    'recommended_mode': 'drive',
                    'recommended_duration_sec': modes['drive']['duration_sec'],
                    'recommended_distance_m': modes['drive']['distance_m'],
                    'recommended_reason': '  Driving suggested due to rain',
                }
        
        return None
    
    def filter_candidates_by_weather(self, candidates, weather_condition):
        """
        Filter place candidates based on weather
        Prioritize indoor places during bad weather
        """
        if not weather_condition or weather_condition not in ['rain', 'extreme_heat', 'extreme_cold']:
            return candidates
        
        # Separate indoor and outdoor
        indoor = [c for c in candidates if c.get('is_indoor') is True]
        outdoor = [c for c in candidates if c.get('is_indoor') is False]
        unknown = [c for c in candidates if c.get('is_indoor') is None]
        
        # Bad weather → prioritize indoor
        if weather_condition in ['rain', 'extreme_cold']:
            logger.info(f"  Weather filter: Prioritizing {len(indoor)} indoor places")
            # Return indoor first, then unknown, then outdoor
            return indoor + unknown + outdoor
        
        # Extreme heat → still prefer indoor but outdoor is ok
        if weather_condition == 'extreme_heat':
            logger.info(f"☀️ Weather filter: Slightly prioritizing indoor places")
            return indoor + unknown + outdoor
        
        return candidates