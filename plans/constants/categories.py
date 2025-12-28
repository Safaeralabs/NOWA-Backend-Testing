"""
Google Places type → NOWA category mapping
"""

# Google Places types to internal category mapping
GOOGLE_TYPES_TO_CATEGORY = {
    # Food & Drink
    'restaurant': 'restaurant',
    'cafe': 'cafe',
    'bar': 'bar',
    'bakery': 'bakery',
    'food': 'restaurant',
    'meal_takeaway': 'casual_dining',
    'meal_delivery': 'casual_dining',
    
    # Culture
    'museum': 'museum',
    'art_gallery': 'gallery',
    'library': 'cultural',
    'theater': 'performance',
    'movie_theater': 'entertainment',
    
    # Outdoor
    'park': 'park',
    'natural_feature': 'nature',
    'campground': 'outdoor_activity',
    'tourist_attraction': 'attraction',
    
    # Shopping
    'shopping_mall': 'shopping',
    'store': 'shopping',
    'clothing_store': 'shopping',
    'book_store': 'bookstore',
    'convenience_store': 'shopping',
    
    # Nightlife
    'night_club': 'nightclub',
    'casino': 'nightlife',
    
    # Sport & Fitness (NEW)
    'stadium': 'sport_venue',
    'gym': 'fitness',
    'fitness_center': 'fitness',
    'sports_complex': 'sport_venue',
    'swimming_pool': 'pool',
    'bowling_alley': 'bowling',
    'amusement_park': 'amusement',
    
    # Other
    'spa': 'wellness',
    'beauty_salon': 'wellness',
    'point_of_interest': 'attraction',
    'establishment': 'general',
}

# Category metadata (for scoring)
CATEGORY_METADATA = {
    'restaurant': {
        'avg_duration_min': 90,
        'noise_level': 'medium',
        'date_friendly': True,
        'conversation_friendly': True,
        'indoor': True,
    },
    'cafe': {
        'avg_duration_min': 45,
        'noise_level': 'low',
        'date_friendly': True,
        'conversation_friendly': True,
        'indoor': True,
    },
    'bar': {
        'avg_duration_min': 90,
        'noise_level': 'high',
        'date_friendly': True,
        'conversation_friendly': False,
        'indoor': True,
        'evening_only': True,
    },
    'nightclub': {
        'avg_duration_min': 120,
        'noise_level': 'very_high',
        'date_friendly': False,
        'conversation_friendly': False,
        'indoor': True,
        'late_night_only': True,
    },
    'museum': {
        'avg_duration_min': 90,
        'noise_level': 'low',
        'date_friendly': True,
        'conversation_friendly': True,
        'indoor': True,
    },
    'park': {
        'avg_duration_min': 60,
        'noise_level': 'low',
        'date_friendly': True,
        'conversation_friendly': True,
        'outdoor': True,
    },
    'sport_venue': {
        'avg_duration_min': 120,
        'noise_level': 'high',
        'date_friendly': False,
        'conversation_friendly': False,
        'outdoor': True,
    },
    'fitness': {
        'avg_duration_min': 60,
        'noise_level': 'medium',
        'date_friendly': False,
        'conversation_friendly': False,
        'indoor': True,
    },
    'pool': {
        'avg_duration_min': 90,
        'noise_level': 'medium',
        'date_friendly': True,
        'conversation_friendly': False,
        'outdoor': True,
    },
    'bowling': {
        'avg_duration_min': 90,
        'noise_level': 'medium',
        'date_friendly': True,
        'conversation_friendly': True,
        'indoor': True,
    },
}


def map_google_types_to_category(types):
    """
    Map Google Places types to internal category
    
    Args:
        types: list of Google Places type strings
        
    Returns:
        str: internal category name or 'general'
    """
    if not types:
        return 'general'
    
    # Try to find best match (prioritize specific over general)
    for type_str in types:
        if type_str in GOOGLE_TYPES_TO_CATEGORY:
            return GOOGLE_TYPES_TO_CATEGORY[type_str]
    
    return 'general'


def get_category_metadata(category):
    """Get metadata for a category with safe defaults"""
    return CATEGORY_METADATA.get(category, {
        'avg_duration_min': 60,
        'noise_level': 'medium',
        'date_friendly': True,
        'conversation_friendly': True,
        'indoor': True,
    })