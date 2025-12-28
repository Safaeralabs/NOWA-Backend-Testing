import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class FatigueCalculator:
    """
    Calculate fatigue score and recommend adjustments
    Score: 0-100 (0 = fresh, 100 = exhausted)
    """
    
    def calculate_fatigue_score(self, stops, current_stop_index, legs):
        """
        Calculate current fatigue based on:
        - Distance walked so far
        - Time walking
        - Number of activities
        - Time of day
        - Activity intensity
        """
        if current_stop_index < 0 or not stops:
            return 0
        
        fatigue = 0
        
        # Get stops completed so far
        completed_stops = stops[:current_stop_index + 1]
        completed_legs = legs[:current_stop_index]
        
        # 1. Walking distance fatigue (0-30 points)
        total_walking_m = sum(
            leg.recommended_distance_m 
            for leg in completed_legs 
            if leg.recommended_mode == 'walk'
        )
        walking_km = total_walking_m / 1000
        
        if walking_km > 5:
            fatigue += 30
        elif walking_km > 3:
            fatigue += 20
        elif walking_km > 1.5:
            fatigue += 10
        
        logger.info(f"📏 Walking distance: {walking_km:.1f}km → +{min(30, int(walking_km * 6))} fatigue")
        
        # 2. Walking time fatigue (0-20 points)
        total_walking_sec = sum(
            leg.recommended_duration_sec 
            for leg in completed_legs 
            if leg.recommended_mode == 'walk'
        )
        walking_hours = total_walking_sec / 3600
        
        if walking_hours > 2:
            fatigue += 20
        elif walking_hours > 1:
            fatigue += 10
        elif walking_hours > 0.5:
            fatigue += 5
        
        logger.info(f"⏱️ Walking time: {walking_hours:.1f}h → +{min(20, int(walking_hours * 10))} fatigue")
        
        # 3. Number of activities fatigue (0-20 points)
        activity_count = len(completed_stops)
        
        if activity_count > 6:
            fatigue += 20
        elif activity_count > 4:
            fatigue += 15
        elif activity_count > 3:
            fatigue += 10
        elif activity_count > 2:
            fatigue += 5
        
        logger.info(f"TARGET Activities completed: {activity_count} → +{min(20, activity_count * 3)} fatigue")
        
        # 4. Time of day fatigue (0-15 points)
        if completed_stops:
            current_time = completed_stops[-1].start_time_utc
            hour = current_time.hour
            
            # Evening hours = more tired
            if hour >= 20:
                fatigue += 15
            elif hour >= 18:
                fatigue += 10
            elif hour >= 16:
                fatigue += 5
            
            logger.info(f"🕐 Time: {hour}:00 → +{min(15, max(0, hour - 15))} fatigue")
        
        # 5. Activity intensity (0-15 points)
        high_intensity_count = sum(
            1 for stop in completed_stops 
            if stop.category in ['museum', 'activity', 'landmark', 'tour']
        )
        
        if high_intensity_count > 3:
            fatigue += 15
        elif high_intensity_count > 2:
            fatigue += 10
        elif high_intensity_count > 1:
            fatigue += 5
        
        logger.info(f"💪 High-intensity activities: {high_intensity_count} → +{high_intensity_count * 5} fatigue")
        
        # Cap at 100
        final_score = min(100, fatigue)
        
        logger.info(f"😓 TOTAL FATIGUE SCORE: {final_score}/100")
        
        return final_score
    
    def should_adapt_plan(self, fatigue_score):
        """
        Determine if plan should be adapted based on fatigue
        
        Returns:
            - None: No adaptation needed
            - 'moderate': Some adjustments (fatigue 50-70)
            - 'high': Significant adjustments (fatigue 70+)
        """
        if fatigue_score >= 70:
            return 'high'
        elif fatigue_score >= 50:
            return 'moderate'
        return None
    
    def get_adaptation_recommendations(self, fatigue_level):
        """
        Get specific recommendations based on fatigue level
        """
        if fatigue_level == 'high':
            return {
                'transport_upgrade': True,  # Walk → Uber/Taxi
                'reduce_walking': True,     # Shorter routes
                'prefer_chill': True,       # Easier activities
                'extend_breaks': True,      # Longer stops
                'message': '🛋️ You might be getting tired. Let me make things easier.'
            }
        elif fatigue_level == 'moderate':
            return {
                'transport_upgrade': False,
                'reduce_walking': True,
                'prefer_chill': False,
                'extend_breaks': True,
                'message': '☕ Taking it a bit easier now.'
            }
        
        return None
    
    def adapt_next_leg(self, leg, fatigue_level, weather=None):
        """
        Adapt a leg based on fatigue and weather
        
        Returns modified leg data or None if no change needed
        """
        if not fatigue_level:
            return None
        
        recommendations = self.get_adaptation_recommendations(fatigue_level)
        
        # High fatigue or bad weather → upgrade to drive
        if recommendations['transport_upgrade']:
            modes = leg.modes_json
            
            # If currently walking and distance > 500m, suggest drive
            if leg.recommended_mode == 'walk' and leg.recommended_distance_m > 500:
                if 'drive' in modes:
                    logger.info(f" Fatigue adaptation: Walk → Drive for {leg.recommended_distance_m}m")
                    return {
                        'recommended_mode': 'drive',
                        'recommended_duration_sec': modes['drive']['duration_sec'],
                        'recommended_distance_m': modes['drive']['distance_m'],
                        'recommended_reason': '🛋️ Upgraded to driving - you deserve a break!',
                    }
        
        # Moderate fatigue → prefer bike over walk for longer distances
        if recommendations['reduce_walking'] and leg.recommended_mode == 'walk':
            modes = leg.modes_json
            
            if leg.recommended_distance_m > 1000 and 'bike' in modes:
                logger.info(f"🚴 Fatigue adaptation: Walk → Bike for {leg.recommended_distance_m}m")
                return {
                    'recommended_mode': 'bike',
                    'recommended_duration_sec': modes['bike']['duration_sec'],
                    'recommended_distance_m': modes['bike']['distance_m'],
                    'recommended_reason': '🚴 Bike suggested to save energy',
                }
        
        return None