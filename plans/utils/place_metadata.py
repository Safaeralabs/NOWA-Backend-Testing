"""
Place Metadata & Suitability Scoring
Defines how suitable each place type is for different occasions
"""

# Suitability scores: 0.0 (terrible) → 1.0 (perfect)
PLACE_SUITABILITY = {
    'cafe': {
        'date_friendly': 0.9,
        'group_friendly': 0.6,
        'solo_friendly': 0.95,
        'conversation_quality': 0.9,
        'noise_level': 0.3,
        'flexible_duration': 0.95,
        'long_commitment': 0.1,
        'exit_safety': 0.95,
        'chemistry_risk': 0.1,
    },
    'restaurant': {
        'date_friendly': 0.7,
        'group_friendly': 0.85,
        'solo_friendly': 0.3,
        'conversation_quality': 0.6,
        'noise_level': 0.6,
        'flexible_duration': 0.4,
        'long_commitment': 0.7,
        'exit_safety': 0.3,
        'chemistry_risk': 0.6,
    },
    'bar': {
        'date_friendly': 0.4,
        'group_friendly': 0.95,
        'solo_friendly': 0.2,
        'conversation_quality': 0.3,
        'noise_level': 0.8,
        'flexible_duration': 0.8,
        'long_commitment': 0.3,
        'exit_safety': 0.7,
        'chemistry_risk': 0.7,
    },
    'museum': {
        'date_friendly': 0.5,
        'group_friendly': 0.6,
        'solo_friendly': 0.9,
        'conversation_quality': 0.4,
        'noise_level': 0.2,
        'flexible_duration': 0.7,
        'long_commitment': 0.6,
        'exit_safety': 0.8,
        'chemistry_risk': 0.5,
    },
    'park': {
        'date_friendly': 0.85,
        'group_friendly': 0.9,
        'solo_friendly': 0.95,
        'conversation_quality': 0.95,
        'noise_level': 0.2,
        'flexible_duration': 0.95,
        'long_commitment': 0.1,
        'exit_safety': 0.95,
        'chemistry_risk': 0.2,
    },
    'landmark': {
        'date_friendly': 0.6,
        'group_friendly': 0.8,
        'solo_friendly': 0.7,
        'conversation_quality': 0.5,
        'noise_level': 0.5,
        'flexible_duration': 0.6,
        'long_commitment': 0.4,
        'exit_safety': 0.9,
        'chemistry_risk': 0.3,
    },
    'viewpoint': {
        'date_friendly': 0.9,
        'group_friendly': 0.7,
        'solo_friendly': 0.95,
        'conversation_quality': 0.8,
        'noise_level': 0.2,
        'flexible_duration': 0.95,
        'long_commitment': 0.1,
        'exit_safety': 0.95,
        'chemistry_risk': 0.2,
    },
    'activity': {
        'date_friendly': 0.3,
        'group_friendly': 0.95,
        'solo_friendly': 0.3,
        'conversation_quality': 0.2,
        'noise_level': 0.7,
        'flexible_duration': 0.3,
        'long_commitment': 0.8,
        'exit_safety': 0.2,
        'chemistry_risk': 0.8,
    },
    'entertainment': {
        'date_friendly': 0.4,
        'group_friendly': 0.9,
        'solo_friendly': 0.4,
        'conversation_quality': 0.2,
        'noise_level': 0.7,
        'flexible_duration': 0.3,
        'long_commitment': 0.8,
        'exit_safety': 0.3,
        'chemistry_risk': 0.7,
    },
    'bookstore': {
        'date_friendly': 0.7,
        'group_friendly': 0.4,
        'solo_friendly': 0.95,
        'conversation_quality': 0.7,
        'noise_level': 0.2,
        'flexible_duration': 0.9,
        'long_commitment': 0.2,
        'exit_safety': 0.95,
        'chemistry_risk': 0.2,
    },
    'dessert': {
        'date_friendly': 0.85,
        'group_friendly': 0.7,
        'solo_friendly': 0.6,
        'conversation_quality': 0.8,
        'noise_level': 0.4,
        'flexible_duration': 0.8,
        'long_commitment': 0.3,
        'exit_safety': 0.9,
        'chemistry_risk': 0.2,
    },
}

# Default suitability for unknown categories
DEFAULT_SUITABILITY = {
    'date_friendly': 0.5,
    'group_friendly': 0.5,
    'solo_friendly': 0.5,
    'conversation_quality': 0.5,
    'noise_level': 0.5,
    'flexible_duration': 0.5,
    'long_commitment': 0.5,
    'exit_safety': 0.5,
    'chemistry_risk': 0.5,
}


def enrich_place_with_suitability(place):
    """
    Add suitability scores to a place based on its category
    
    Args:
        place: dict with at least 'category' field
    
    Returns:
        place dict with added 'suitability' field
    """
    category = place.get('category', 'other')
    suitability = PLACE_SUITABILITY.get(category, DEFAULT_SUITABILITY).copy()
    
    # Store in place
    place['suitability'] = suitability
    
    return place


def get_suitability_for_category(category):
    """
    Get suitability scores for a specific category
    
    Args:
        category: str category name
    
    Returns:
        dict of suitability scores
    """
    return PLACE_SUITABILITY.get(category, DEFAULT_SUITABILITY).copy()


def enrich_candidates(candidates):
    """
    Enrich list of candidates with suitability scores
    
    Args:
        candidates: list of place dicts
    
    Returns:
        list of enriched place dicts
    """
    return [enrich_place_with_suitability(place) for place in candidates]