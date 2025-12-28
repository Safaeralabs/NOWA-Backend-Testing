import logging
from typing import List, Dict, Optional
from math import radians, sin, cos, sqrt, atan2

logger = logging.getLogger(__name__)


class SwapScoringEngine:
    """Score replacement candidates for stop swapping"""
    
    def score_candidates(
        self,
        candidates: List[Dict],
        current_stop,
        prev_stop=None,
        next_stop=None,
        constraints: Dict = None
    ) -> Optional[Dict]:
        """Score and return best replacement candidate"""
        
        if not candidates:
            return None
        
        constraints = constraints or {}
        
        scored = []
        for candidate in candidates:
            score = self._score_candidate(
                candidate=candidate,
                current_stop=current_stop,
                prev_stop=prev_stop,
                next_stop=next_stop,
                constraints=constraints
            )
            
            if score > 0:
                scored.append({
                    'candidate': candidate,
                    'score': score
                })
        
        if not scored:
            logger.warning("No candidates scored positively")
            return None
        
        scored.sort(key=lambda x: x['score'], reverse=True)
        
        best = scored[0]
        logger.info(f"Best candidate: {best['candidate']['name']} (score: {best['score']:.2f})")
        
        return best['candidate']
    
    def _score_candidate(
        self,
        candidate: Dict,
        current_stop,
        prev_stop,
        next_stop,
        constraints: Dict
    ) -> float:
        """Score a single candidate"""
        
        score = 100.0
        
        # Distance penalty
        distance_penalty = self._calculate_distance_penalty(
            candidate=candidate,
            current_stop=current_stop,
            prev_stop=prev_stop,
            next_stop=next_stop
        )
        score -= distance_penalty
        
        # Rating bonus
        rating = candidate.get('rating', 0)
        if rating >= 4.5:
            score += 15
        elif rating >= 4.0:
            score += 10
        elif rating >= 3.5:
            score += 5
        elif rating < 3.0:
            score -= 10
        
        # Price level match
        max_price = constraints.get('max_price_level')
        if max_price is not None:
            candidate_price = candidate.get('price_level')
            if candidate_price is not None:
                if candidate_price > max_price:
                    score -= 50
                elif candidate_price == max_price:
                    score += 5
                elif candidate_price < max_price:
                    score += 10
        
        # Category match
        if candidate.get('category') == constraints.get('category'):
            score += 20
        
        # Indoor/outdoor match
        if constraints.get('prefer_indoor'):
            if candidate.get('is_indoor'):
                score += 15
            elif candidate.get('is_indoor') == False:
                score -= 20
        
        return score
    
    def _calculate_distance_penalty(
        self,
        candidate: Dict,
        current_stop,
        prev_stop,
        next_stop
    ) -> float:
        """Calculate penalty based on added travel distance"""
        
        def haversine(lat1, lng1, lat2, lng2):
            lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])
            dlat = lat2 - lat1
            dlng = lng2 - lng1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            return 6371000 * c
        
        current_lat = float(current_stop.lat)
        current_lng = float(current_stop.lng)
        
        candidate_lat = candidate['lat']
        candidate_lng = candidate['lng']
        
        current_total_dist = 0
        new_total_dist = 0
        
        if prev_stop:
            prev_lat = float(prev_stop.lat)
            prev_lng = float(prev_stop.lng)
            
            current_total_dist += haversine(prev_lat, prev_lng, current_lat, current_lng)
            new_total_dist += haversine(prev_lat, prev_lng, candidate_lat, candidate_lng)
        
        if next_stop:
            next_lat = float(next_stop.lat)
            next_lng = float(next_stop.lng)
            
            current_total_dist += haversine(current_lat, current_lng, next_lat, next_lng)
            new_total_dist += haversine(candidate_lat, candidate_lng, next_lat, next_lng)
        
        added_distance = new_total_dist - current_total_dist
        penalty = max(0, added_distance / 100)
        
        return min(penalty, 40)