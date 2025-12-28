import logging

logger = logging.getLogger(__name__)


class ModeRecommendationEngine:
    """Smart mode selection based on multiple factors"""
    
    def recommend_mode(
        self,
        modes_data: dict,
        energy: int = 2,
        weather: dict = None,
        fatigue_score: float = 0,
        avoid_constraints: list = None
    ) -> dict:
        """Recommend best travel mode"""
        
        weather = weather or {}
        avoid_constraints = avoid_constraints or []
        
        walk_data = modes_data.get('walk', {})
        bike_data = modes_data.get('bike', {})
        drive_data = modes_data.get('drive', {})
        
        walk_distance_m = walk_data.get('distance_m', 0)
        walk_duration_min = walk_data.get('duration_sec', 0) / 60
        
        avoid_walking = 'too_much_walking' in avoid_constraints
        is_rain = weather.get('is_rain', False)
        is_bad_weather = weather.get('is_bad_weather', False)
        
        walk_threshold = self._get_walk_threshold(energy, fatigue_score)
        bike_threshold = 4000
        
        # Very short - always walk
        if walk_distance_m < 300:
            if is_rain and 'drive' in modes_data:
                return {"mode": "drive", "reason": "Very short but raining"}
            return {"mode": "walk", "reason": "Very short distance"}
        
        # User wants to avoid walking
        if avoid_walking and 'drive' in modes_data:
            if walk_distance_m > 600:
                return {"mode": "drive", "reason": "Avoiding walking as requested"}
        
        # Rain handling
        if is_rain:
            if walk_distance_m > 800 and 'drive' in modes_data:
                return {"mode": "drive", "reason": "Raining, prefer covered transport"}
            elif walk_distance_m > 400:
                return {
                    "mode": "drive" if 'drive' in modes_data else "walk",
                    "reason": "Light rain, short drive" if 'drive' in modes_data else "Short walk despite rain"
                }
        
        # Walking distance
        if walk_distance_m <= walk_threshold:
            return {
                "mode": "walk",
                "reason": self._get_walk_reason(walk_distance_m, walk_duration_min, weather, energy)
            }
        
        # Bike range
        if bike_threshold >= walk_distance_m > walk_threshold and 'bike' in modes_data:
            if not is_bad_weather:
                return {"mode": "bike", "reason": f"Good distance for biking ({walk_distance_m}m)"}
        
        # Longer distance - drive
        if 'drive' in modes_data:
            return {"mode": "drive", "reason": self._get_drive_reason(walk_distance_m, fatigue_score)}
        
        return {"mode": "walk", "reason": "Default to walking"}
    
    def _get_walk_threshold(self, energy: int, fatigue_score: float) -> int:
        """Calculate max walking distance"""
        base_thresholds = {
            0: 600,
            1: 1000,
            2: 1500,
            3: 2000
        }
        
        base = base_thresholds.get(energy, 1200)
        fatigue_penalty = min(fatigue_score * 100, base * 0.5)
        
        return int(base - fatigue_penalty)
    
    def _get_walk_reason(self, distance_m: int, duration_min: float, weather: dict, energy: int) -> str:
        """Generate reason for walking"""
        reasons = []
        
        if distance_m < 500:
            reasons.append("very short")
        elif distance_m < 1000:
            reasons.append("walkable")
        else:
            reasons.append("good walk")
        
        if weather.get('is_clear'):
            reasons.append("nice weather")
        
        if energy >= 2:
            reasons.append("good energy")
        
        if duration_min < 5:
            reasons.append(f"{int(duration_min)} min")
        elif duration_min < 15:
            reasons.append(f"~{int(duration_min)} min walk")
        
        return ", ".join(reasons[:3]).capitalize()
    
    def _get_drive_reason(self, distance_m: int, fatigue_score: float) -> str:
        """Generate reason for driving"""
        if distance_m > 5000:
            return f"Long distance ({distance_m/1000:.1f}km)"
        elif fatigue_score > 5:
            return "Save energy, you've been walking a lot"
        else:
            return f"Faster option ({distance_m/1000:.1f}km)"
    
    def calculate_fatigue(
        self,
        accumulated_walking_min: int,
        num_stops: int,
        time_of_day_hour: int,
        weather: dict = None
    ) -> float:
        """Calculate fatigue score (0-10)"""
        
        walk_fatigue = accumulated_walking_min * 0.1
        stop_fatigue = num_stops * 0.3
        
        if 14 <= time_of_day_hour <= 16:
            time_fatigue = 1.5
        elif time_of_day_hour >= 19:
            time_fatigue = 2.0
        else:
            time_fatigue = 0
        
        weather_fatigue = 0
        if weather:
            if weather.get('is_rain'):
                weather_fatigue += 0.5
            if weather.get('is_extreme_heat'):
                weather_fatigue += 1.0
        
        total = walk_fatigue + stop_fatigue + time_fatigue + weather_fatigue
        
        return min(total, 10.0)