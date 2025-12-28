"""
Occasion Scoring Engine
Ranks places based on how well they fit the occasion profile
"""
import logging
from .place_metadata import enrich_place_with_suitability

logger = logging.getLogger(__name__)


def score_place_for_occasion(place, occasion_profile):
    """
    Calculate how well a place fits an occasion profile
    
    Args:
        place: dict with place data (must have 'suitability' or will be enriched)
        occasion_profile: OccasionProfile instance
    
    Returns:
        float score (higher = better fit)
    """
    # Ensure place has suitability scores
    if 'suitability' not in place:
        place = enrich_place_with_suitability(place)
    
    suitability = place.get('suitability', {})
    category = place.get('category', 'other')
    
    score = 0.0
    
    # 1. Apply suitability weights
    for attribute, weight in occasion_profile.weights.items():
        if attribute == 'rating':
            # Special case: rating is direct field, not suitability
            rating = place.get('rating', 0)
            if rating:
                score += (rating / 5.0) * weight
        else:
            # Normal suitability attribute
            if attribute in suitability:
                score += suitability[attribute] * weight
    
    # 2. Apply category penalties/bonuses
    if category in occasion_profile.category_penalties:
        score += occasion_profile.category_penalties[category]
    
    # 3. Base quality boost (rating)
    rating = place.get('rating', 0)
    if rating:
        score += (rating / 5.0) * 0.3  # Small boost for quality
    
    return score


def rank_candidates_by_occasion(candidates, occasion_profile):
    """
    Rank all candidates by how well they fit the occasion
    
    Args:
        candidates: list of place dicts
        occasion_profile: OccasionProfile instance
    
    Returns:
        list of place dicts, sorted by occasion fit (best first)
    """
    logger.info(f"  Ranking {len(candidates)} candidates for occasion: {occasion_profile.name}")
    
    scored_places = []
    
    for place in candidates:
        # Enrich with suitability if needed
        if 'suitability' not in place:
            place = enrich_place_with_suitability(place)
        
        # Calculate occasion score
        occasion_score = score_place_for_occasion(place, occasion_profile)
        
        scored_places.append({
            'place': place,
            'occasion_score': occasion_score
        })
    
    # Sort by occasion score (descending)
    scored_places.sort(key=lambda x: x['occasion_score'], reverse=True)
    
    # Log top candidates
    if scored_places:
        top_5 = scored_places[:5]
        logger.info(f"  Top 5 candidates for {occasion_profile.name}:")
        for i, item in enumerate(top_5, 1):
            place = item['place']
            score = item['occasion_score']
            logger.info(f"  {i}. {place['name']} ({place.get('category')}) - Score: {score:.2f}")
    
    # Return just the places (sorted)
    return [item['place'] for item in scored_places]


def filter_by_occasion_rules(candidates, occasion_profile, position='any'):
    """
    Filter candidates based on occasion-specific rules
    
    Args:
        candidates: list of place dicts
        occasion_profile: OccasionProfile instance
        position: str - 'first', 'last', or 'any'
    
    Returns:
        filtered list of candidates
    """
    rules = occasion_profile.rules
    
    # Filter for first stop
    if position == 'first' and 'first_stop_categories' in rules:
        allowed = rules['first_stop_categories']
        candidates = [c for c in candidates if c.get('category') in allowed]
        logger.info(f"TARGET First stop filter: {len(candidates)} candidates in {allowed}")
    
    # Filter for last stop
    if position == 'last' and 'last_stop_categories' in rules:
        allowed = rules['last_stop_categories']
        candidates = [c for c in candidates if c.get('category') in allowed]
        logger.info(f"TARGET Last stop filter: {len(candidates)} candidates in {allowed}")
    
    # Avoid categories for first stop
    if position == 'first' and 'avoid_first_stop' in rules:
        avoid = rules['avoid_first_stop']
        candidates = [c for c in candidates if c.get('category') not in avoid]
        logger.info(f"🚫 Avoiding {avoid} for first stop")
    
    # Require minimum rating
    if rules.get('require_high_rating'):
        candidates = [c for c in candidates if c.get('rating', 0) >= 4.0]
        logger.info(f"⭐ High rating filter: {len(candidates)} candidates with 4.0+")
    
    # Require exit safety (for dates)
    if rules.get('require_exit_safety'):
        candidates = [
            c for c in candidates 
            if c.get('suitability', {}).get('exit_safety', 0) >= 0.7
        ]
        logger.info(f"🚪 Exit safety filter: {len(candidates)} safe candidates")
    
    return candidates


def apply_occasion_intelligence(candidates, occasion_profile, position='any'):
    """
    Complete occasion-based ranking and filtering
    
    Args:
        candidates: list of place dicts
        occasion_profile: OccasionProfile instance
        position: str - 'first', 'last', or 'any'
    
    Returns:
        list of candidates, ranked and filtered for occasion
    """
    logger.info(f"  Applying occasion intelligence: {occasion_profile.name} (position: {position})")
    
    # 1. Filter by rules first
    filtered = filter_by_occasion_rules(candidates, occasion_profile, position)
    
    if not filtered:
        logger.warning(f"WARNING -  No candidates passed filters, using unfiltered")
        filtered = candidates
    
    # 2. Rank by occasion fit
    ranked = rank_candidates_by_occasion(filtered, occasion_profile)
    
    logger.info(f"READY Occasion intelligence complete: {len(ranked)} candidates ranked")
    
    return ranked