"""
Unified scoring engine - integrates all logic
"""
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
import logging
import math

from plans.constants.themes import get_theme_preset
from plans.constants.categories import map_google_types_to_category, get_category_metadata
from plans.constants.dayparts import get_daypart
from .time_engine import is_open_at, daypart_category_modifier
from .budget_engine import budget_match_score, overpriced_penalty

logger = logging.getLogger(__name__)


@dataclass
class PlaceCandidate:
    """Normalized place data structure"""
    place_id: str
    name: str
    lat: float
    lng: float
    types: List[str]
    category: str
    rating: Optional[float] = None
    user_ratings_total: Optional[int] = None
    price_level: Optional[int] = None
    business_status: Optional[str] = None
    opening_hours: Optional[Dict] = None
    photo_reference: Optional[str] = None
    vicinity: Optional[str] = None
    
    # Computed fields
    is_open: Optional[bool] = None
    open_confidence: Optional[str] = None
    open_reason: Optional[str] = None


def normalize_place(raw_place):
    """
    Convert Google Places API response to PlaceCandidate
    
    Args:
        raw_place: dict from Google Places API
        
    Returns:
        PlaceCandidate
    """
    # Extract basic fields
    place_id = raw_place.get('place_id', '')
    name = raw_place.get('name', 'Unknown')
    
    # Location
    geometry = raw_place.get('geometry', {})
    location = geometry.get('location', {})
    lat = location.get('lat', 0.0)
    lng = location.get('lng', 0.0)
    
    # Types and category
    types = raw_place.get('types', [])
    category = map_google_types_to_category(types)
    
    # Rating
    rating = raw_place.get('rating')
    user_ratings_total = raw_place.get('user_ratings_total')
    
    # Price level
    price_level = raw_place.get('price_level')
    
    # Business status
    business_status = raw_place.get('business_status', 'OPERATIONAL')
    
    # Opening hours
    opening_hours = raw_place.get('opening_hours')
    
    # Photos
    photos = raw_place.get('photos', [])
    photo_reference = photos[0].get('photo_reference') if photos else None
    
    # Vicinity
    vicinity = raw_place.get('vicinity', '')
    
    return PlaceCandidate(
        place_id=place_id,
        name=name,
        lat=lat,
        lng=lng,
        types=types,
        category=category,
        rating=rating,
        user_ratings_total=user_ratings_total,
        price_level=price_level,
        business_status=business_status,
        opening_hours=opening_hours,
        photo_reference=photo_reference,
        vicinity=vicinity,
    )


def score_candidate_for_slot(candidate, slot_ctx):
    """
    Main scoring function - integrates all logic
    
    Args:
        candidate: PlaceCandidate object
        slot_ctx: dict with:
            - mode: str
            - theme: str or None
            - dt_local: datetime in local timezone
            - duration_min: int
            - daypart: str
            - budget_feeling: str
            - avoid_list: list of str
            - prev_stop: dict with lat/lng (optional)
            - next_stop: dict with lat/lng (optional, for swaps)
            - mood: str (optional)
            - energy: int 0-3 (optional)
            - social: int 0-3 (optional)
            
    Returns:
        float: final score
    """
    score = 0.0
    
    # Get theme preset
    mode = slot_ctx.get('mode', 'today')
    theme = slot_ctx.get('theme')
    theme_preset = get_theme_preset(mode, theme)
    
    # 1) BASE QUALITY SCORE
    score += _base_quality_score(candidate, theme_preset)
    
    # 2) DISTANCE SCORE
    score += _distance_score(candidate, slot_ctx)
    
    # 3) THEME CATEGORY SCORE
    score += _theme_category_score(candidate, theme_preset)
    
    # 4) DAYPART MODIFIER
    daypart = slot_ctx.get('daypart', get_daypart(slot_ctx.get('dt_local')))
    score += daypart_category_modifier(daypart, candidate.category, mode, theme)
    
    # 5) BUDGET SCORE
    budget_feeling = slot_ctx.get('budget_feeling', 'normal')
    budget_weight = theme_preset.get('budget_weight', 0.5)
    score += budget_weight * budget_match_score(candidate.price_level, budget_feeling)
    
    # 6) OVERPRICED PENALTY
    avoid_list = slot_ctx.get('avoid_list', [])
    score += overpriced_penalty(candidate.price_level, avoid_list)
    
    # 7) OPEN HOURS CHECK
    dt_local = slot_ctx.get('dt_local')
    duration_min = slot_ctx.get('duration_min', 60)
    if dt_local:
        is_open, confidence, reason = is_open_at(
            candidate.__dict__,
            dt_local,
            duration_min
        )
        
        # Store for later use
        candidate.is_open = is_open
        candidate.open_confidence = confidence
        candidate.open_reason = reason
        
        open_hours_weight = theme_preset.get('open_hours_weight', 0.8)
        
        if is_open is False:
            # Place is closed - huge penalty
            score -= 100.0 * open_hours_weight
        elif is_open is None:
            # Unknown hours - small penalty
            score -= 0.5 * open_hours_weight
        # is_open True: no penalty
    
    # 8) FRICTION PENALTIES
    score += _friction_penalties(candidate, slot_ctx, theme_preset)
    
    # 9) POPULARITY MODIFIER
    popularity_weight = theme_preset.get('popularity_weight', 0.0)
    if popularity_weight != 0:
        score += _popularity_score(candidate, popularity_weight)
    
    # 10) DATE-SPECIFIC REQUIREMENTS
    if mode == 'date':
        score += _date_requirements_score(candidate, theme_preset)
    
    return score


def _base_quality_score(candidate, theme_preset):
    """Base score from rating and popularity"""
    score = 0.0
    
    if candidate.rating:
        # Rating 0-5 -> score -2 to +2
        score += (candidate.rating - 3.0) * 0.7
    
    # Boost if highly rated
    if candidate.rating and candidate.rating >= 4.5:
        score += 0.5
    
    return score


def _distance_score(candidate, slot_ctx):
    """Score based on distance from previous/next stops"""
    score = 0.0
    
    prev_stop = slot_ctx.get('prev_stop')
    next_stop = slot_ctx.get('next_stop')
    
    if prev_stop:
        dist_km = _haversine_distance(
            prev_stop['lat'], prev_stop['lng'],
            candidate.lat, candidate.lng
        )
        
        # Prefer 0.5-2km distance
        if dist_km < 0.3:
            score -= 0.5  # Too close
        elif 0.3 <= dist_km <= 2.0:
            score += 1.0  # Ideal
        elif 2.0 < dist_km <= 5.0:
            score += 0.3  # Acceptable
        else:
            score -= (dist_km - 5.0) * 0.3  # Penalize far distances
    
    # For swaps: consider detour cost
    if prev_stop and next_stop:
        # Calculate detour
        direct_dist = _haversine_distance(
            prev_stop['lat'], prev_stop['lng'],
            next_stop['lat'], next_stop['lng']
        )
        
        detour_dist = (
            _haversine_distance(prev_stop['lat'], prev_stop['lng'], candidate.lat, candidate.lng) +
            _haversine_distance(candidate.lat, candidate.lng, next_stop['lat'], next_stop['lng'])
        )
        
        detour = detour_dist - direct_dist
        
        # Penalize large detours
        if detour > 2.0:
            score -= detour * 0.5
    
    return score


def _theme_category_score(candidate, theme_preset):
    """Score based on theme category preferences"""
    score = 0.0
    
    categories_boost = theme_preset.get('categories_boost', {})
    categories_penalty = theme_preset.get('categories_penalty', {})
    
    # Check boost
    if candidate.category in categories_boost:
        score += categories_boost[candidate.category]
    
    # Check penalty
    if candidate.category in categories_penalty:
        score += categories_penalty[candidate.category]  # Already negative
    
    return score


def _friction_penalties(candidate, slot_ctx, theme_preset):
    """Apply friction penalties based on avoid list and theme"""
    score = 0.0
    
    avoid_list = slot_ctx.get('avoid_list', [])
    penalties = theme_preset.get('penalties', {})
    
    metadata = get_category_metadata(candidate.category)
    
    # Noise penalty
    if 'noisy_crowds' in avoid_list or 'noise' in avoid_list:
        noise_level = metadata.get('noise_level', 'medium')
        if noise_level in ['high', 'very_high']:
            score -= penalties.get('noise', 0.5) * 1.5
    
    # Crowds penalty
    if 'crowds' in avoid_list or 'noisy_crowds' in avoid_list:
        if candidate.user_ratings_total and candidate.user_ratings_total > 1000:
            score -= penalties.get('crowds', 0.5)
    
    # Walking penalty (based on distance)
    if 'too_much_walking' in avoid_list:
        prev_stop = slot_ctx.get('prev_stop')
        if prev_stop:
            dist_km = _haversine_distance(
                prev_stop['lat'], prev_stop['lng'],
                candidate.lat, candidate.lng
            )
            if dist_km > 1.5:
                score -= penalties.get('walking', 0.3) * dist_km
    
    return score


def _popularity_score(candidate, weight):
    """
    Score modifier based on popularity
    
    Positive weight = prefer popular
    Negative weight = prefer hidden gems
    """
    if not candidate.user_ratings_total:
        return 0.0
    
    # Normalize to 0-1 scale (assume max 5000 reviews)
    normalized = min(candidate.user_ratings_total / 5000.0, 1.0)
    
    return weight * normalized


def _date_requirements_score(candidate, theme_preset):
    """Additional scoring for date mode"""
    score = 0.0
    
    date_reqs = theme_preset.get('date_requirements', {})
    metadata = get_category_metadata(candidate.category)
    
    # Conversation friendly requirement
    if date_reqs.get('conversation_friendly'):
        if not metadata.get('conversation_friendly'):
            score -= 2.0
    
    # Quiet essential
    if date_reqs.get('quiet_essential'):
        if metadata.get('noise_level') in ['high', 'very_high']:
            score -= 3.0
    
    return score


def _haversine_distance(lat1, lng1, lat2, lng2):
    """
    Calculate distance between two points in km
    """
    from math import radians, sin, cos, sqrt, atan2
    
    R = 6371  # Earth radius in km
    
    lat1_rad = radians(lat1)
    lat2_rad = radians(lat2)
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    
    a = sin(dlat/2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlng/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    
    return R * c