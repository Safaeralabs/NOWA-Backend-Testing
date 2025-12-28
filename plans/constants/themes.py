"""
Theme presets for all modes (Today, Travel, Date)
Each theme defines category weights, pacing, and constraints
"""

MODES = ['today', 'travel', 'date']

# Theme presets by mode
THEME_PRESETS = {
    'today': {
        'chill_scenic': {
            'label': 'Chill & Scenic 🌿',
            'categories_boost': {
                'park': 1.5,
                'viewpoint': 1.3,
                'nature': 1.4,
                'cafe': 1.2,
                'garden': 1.3,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'bar': -1.0,
                'shopping': -0.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 4),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.8,
                'crowds': 0.6,
                'walking': 0.2,
                'overpriced': 0.4,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 0.8,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'coffee_walk': {
            'label': 'Coffee & Walk ☕',
            'categories_boost': {
                'cafe': 1.8,
                'bakery': 1.4,
                'park': 1.3,
                'bookstore': 1.2,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'bar': -1.5,
                'sport_venue': -1.0,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (3, 5),
                'duration_style': 'short',
            },
            'penalties': {
                'noise': 0.7,
                'crowds': 0.5,
                'walking': 0.1,
                'overpriced': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.5,
                'late_night_penalty_multiplier': 2.0,
            },
        },
        
        'food_break': {
            'label': 'Food Break 🍜',
            'categories_boost': {
                'restaurant': 1.6,
                'cafe': 1.3,
                'bakery': 1.2,
                'casual_dining': 1.4,
            },
            'categories_penalty': {
                'museum': -0.5,
                'nightclub': -2.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (1, 3),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.4,
                'crowds': 0.3,
                'walking': 0.4,
                'overpriced': 0.6,
            },
            'budget_weight': 0.7,
            'open_hours_weight': 1.0,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.0,
            },
        },
        
        'quick_explore': {
            'label': 'Quick Explore 🧭',
            'categories_boost': {
                'attraction': 1.4,
                'viewpoint': 1.3,
                'museum': 1.2,
                'gallery': 1.2,
                'park': 1.1,
            },
            'categories_penalty': {
                'nightclub': -2.0,
            },
            'pacing': {
                'speed': 'fast',
                'stop_count_hint': (4, 6),
                'duration_style': 'short',
            },
            'penalties': {
                'noise': 0.5,
                'crowds': 0.4,
                'walking': 0.2,
                'overpriced': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'shopping_stroll': {
            'label': 'Shopping Stroll 🛍',
            'categories_boost': {
                'shopping': 1.7,
                'bookstore': 1.3,
                'cafe': 1.2,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'bar': -1.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (3, 5),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.5,
                'crowds': 0.3,
                'walking': 0.3,
                'overpriced': 0.3,
            },
            'budget_weight': 0.5,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'culture_light': {
            'label': 'Culture Light  ',
            'categories_boost': {
                'museum': 1.6,
                'gallery': 1.5,
                'cultural': 1.4,
                'performance': 1.3,
                'cafe': 1.1,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'shopping': -0.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 4),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.6,
                'crowds': 0.5,
                'walking': 0.3,
                'overpriced': 0.4,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'hidden_gems': {
            'label': 'Hidden Gems 🔍',
            'categories_boost': {
                'attraction': 1.3,
                'cafe': 1.3,
                'gallery': 1.4,
                'bookstore': 1.3,
                'park': 1.2,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'chain_restaurant': -1.5,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (3, 5),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.6,
                'crowds': 0.7,
                'walking': 0.2,
                'overpriced': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.8,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
            'popularity_weight': -0.3,  # Prefer less popular
        },
        
        'sport_move': {
            'label': 'Sport & Move 🏃',
            'categories_boost': {
                'park': 1.6,
                'fitness': 1.4,
                'pool': 1.3,
                'outdoor_activity': 1.5,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'bar': -1.5,
                'shopping': -1.0,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (2, 4),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.3,
                'crowds': 0.4,
                'walking': 0.0,  # Don't penalize walking
                'overpriced': 0.5,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 2.0,
            },
            'sport_specific': {
                'intensity_level': 'low',
                'prefer_outdoor': True,
            },
        },
    },
    
    'travel': {
        'city_highlights': {
            'label': 'City Highlights 🏛',
            'categories_boost': {
                'attraction': 1.7,
                'museum': 1.5,
                'viewpoint': 1.6,
                'cultural': 1.4,
            },
            'categories_penalty': {
                'nightclub': -1.5,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (4, 6),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.3,
                'crowds': 0.2,
                'walking': 0.3,
                'overpriced': 0.4,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.0,
            },
            'popularity_weight': 0.4,  # Prefer popular
        },
        
        'food_tour': {
            'label': 'Food Tour 🍽',
            'categories_boost': {
                'restaurant': 1.8,
                'cafe': 1.4,
                'bakery': 1.3,
                'casual_dining': 1.5,
            },
            'categories_penalty': {
                'museum': -0.5,
                'nightclub': -2.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (3, 5),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.4,
                'crowds': 0.3,
                'walking': 0.4,
                'overpriced': 0.5,
            },
            'budget_weight': 0.6,
            'open_hours_weight': 1.0,
            'time_safety': {
                'bar_penalty_multiplier': 1.0,
                'late_night_penalty_multiplier': 0.5,
            },
        },
        
        'local_vibes': {
            'label': 'Local Vibes 🏘',
            'categories_boost': {
                'cafe': 1.5,
                'park': 1.4,
                'attraction': 1.2,
                'restaurant': 1.3,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'chain_restaurant': -1.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (3, 5),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.5,
                'crowds': 0.6,
                'walking': 0.2,
                'overpriced': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.8,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.0,
            },
            'popularity_weight': -0.2,  # Prefer less touristy
        },
        
        'art_culture': {
            'label': 'Art & Culture 🎭',
            'categories_boost': {
                'museum': 1.8,
                'gallery': 1.7,
                'performance': 1.5,
                'cultural': 1.6,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'shopping': -0.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (3, 5),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.7,
                'crowds': 0.4,
                'walking': 0.3,
                'overpriced': 0.3,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'nature_views': {
            'label': 'Nature & Views 🌄',
            'categories_boost': {
                'park': 1.8,
                'nature': 1.7,
                'viewpoint': 1.9,
                'outdoor_activity': 1.5,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'shopping': -1.0,
                'bar': -1.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 4),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.8,
                'crowds': 0.5,
                'walking': 0.1,
                'overpriced': 0.4,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 0.7,
            'time_safety': {
                'bar_penalty_multiplier': 2.5,
                'late_night_penalty_multiplier': 2.0,
            },
        },
        
        'shopping_tour': {
            'label': 'Shopping Tour 🛍',
            'categories_boost': {
                'shopping': 1.9,
                'cafe': 1.2,
                'restaurant': 1.1,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'museum': -0.5,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (3, 5),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.4,
                'crowds': 0.2,
                'walking': 0.4,
                'overpriced': 0.2,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
        },
        
        'off_beaten_path': {
            'label': 'Off the Beaten Path 🧭',
            'categories_boost': {
                'attraction': 1.4,
                'nature': 1.5,
                'cafe': 1.3,
                'gallery': 1.4,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'chain_restaurant': -2.0,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (3, 5),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.6,
                'crowds': 0.8,
                'walking': 0.2,
                'overpriced': 0.6,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.7,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.0,
            },
            'popularity_weight': -0.5,  # Strongly prefer less popular
        },
        
        'sport_stadiums': {
            'label': 'Sport & Stadiums 🏟',
            'categories_boost': {
                'sport_venue': 1.9,
                'museum': 1.2,  # Sports museums
                'attraction': 1.1,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'shopping': -1.0,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (2, 4),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.2,
                'crowds': 0.3,
                'walking': 0.3,
                'overpriced': 0.4,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 1.0,  # Stadiums have strict hours
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 2.0,
            },
            'sport_specific': {
                'intensity_level': 'low',  # Spectator, not participant
                'prefer_outdoor': True,
            },
        },
    },
    
    'date': {
        'casual_easy': {
            'label': 'Casual & Easy 🙂',
            'categories_boost': {
                'cafe': 1.7,
                'park': 1.5,
                'casual_dining': 1.4,
            },
            'categories_penalty': {
                'nightclub': -2.5,
                'sport_venue': -1.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 3),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.9,
                'crowds': 0.7,
                'walking': 0.4,
                'overpriced': 0.5,
                'awkward_silence': 0.8,
            },
            'budget_weight': 0.5,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.0,
            },
            'date_requirements': {
                'conversation_friendly': True,
                'low_pressure': True,
            },
        },
        
        'conversation_first': {
            'label': 'Conversation First 💬',
            'categories_boost': {
                'cafe': 1.9,
                'park': 1.6,
                'quiet_restaurant': 1.7,
            },
            'categories_penalty': {
                'bar': -1.5,
                'nightclub': -3.0,
                'sport_venue': -2.0,
                'entertainment': -1.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 3),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 1.2,
                'crowds': 0.9,
                'walking': 0.3,
                'overpriced': 0.4,
                'awkward_silence': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 2.5,
                'late_night_penalty_multiplier': 1.5,
            },
            'date_requirements': {
                'conversation_friendly': True,
                'quiet_essential': True,
            },
        },
        
        'playful_fun': {
            'label': 'Playful & Fun 🎈',
            'categories_boost': {
                'bowling': 1.8,
                'amusement': 1.7,
                'cafe': 1.3,
                'casual_dining': 1.4,
            },
            'categories_penalty': {
                'nightclub': -2.0,
                'museum': -0.5,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (2, 3),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.4,
                'crowds': 0.5,
                'walking': 0.3,
                'overpriced': 0.6,
                'awkward_silence': 0.3,
            },
            'budget_weight': 0.5,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 1.0,
                'late_night_penalty_multiplier': 0.5,
            },
            'date_requirements': {
                'activity_based': True,
                'ice_breaker': True,
            },
        },
        
        'romantic_cozy': {
            'label': 'Romantic & Cozy 🕯',
            'categories_boost': {
                'restaurant': 1.9,
                'viewpoint': 1.7,
                'park': 1.5,
                'bar': 1.4,  # Wine bar
            },
            'categories_penalty': {
                'nightclub': -3.0,
                'sport_venue': -2.0,
                'shopping': -1.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 3),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.8,
                'crowds': 0.7,
                'walking': 0.3,
                'overpriced': 0.2,
                'awkward_silence': 0.6,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 0.5,  # Bars OK for this theme
                'late_night_penalty_multiplier': 0.3,
            },
            'date_requirements': {
                'intimate': True,
                'conversation_friendly': True,
            },
        },
        
        'walk_talk': {
            'label': 'Walk & Talk 🚶‍♀️',
            'categories_boost': {
                'park': 1.9,
                'viewpoint': 1.7,
                'cafe': 1.5,
                'nature': 1.6,
            },
            'categories_penalty': {
                'nightclub': -3.0,
                'bar': -1.5,
                'shopping': -0.5,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 4),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.9,
                'crowds': 0.6,
                'walking': 0.0,  # Don't penalize walking
                'overpriced': 0.5,
                'awkward_silence': 0.2,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.8,
            'time_safety': {
                'bar_penalty_multiplier': 2.0,
                'late_night_penalty_multiplier': 1.5,
            },
            'date_requirements': {
                'conversation_friendly': True,
                'outdoor_preferred': True,
            },
        },
        
        'food_wine': {
            'label': 'Food & Wine 🍷',
            'categories_boost': {
                'restaurant': 1.9,
                'bar': 1.6,  # Wine bar
                'cafe': 1.3,
            },
            'categories_penalty': {
                'nightclub': -3.0,
                'sport_venue': -2.0,
                'fast_food': -2.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 3),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.7,
                'crowds': 0.5,
                'walking': 0.4,
                'overpriced': 0.2,
                'awkward_silence': 0.7,
            },
            'budget_weight': 0.3,
            'open_hours_weight': 1.0,
            'time_safety': {
                'bar_penalty_multiplier': 0.3,  # Wine bars OK
                'late_night_penalty_multiplier': 0.5,
            },
            'date_requirements': {
                'conversation_friendly': True,
                'food_focused': True,
            },
        },
        
        'night_vibe': {
            'label': 'Night Vibe 🌙',
            'categories_boost': {
                'bar': 1.8,
                'restaurant': 1.6,
                'viewpoint': 1.5,
                'nightlife': 1.4,
            },
            'categories_penalty': {
                'nightclub': -1.0,  # Less penalty for this theme
                'museum': -1.5,
                'park': -1.0,
            },
            'pacing': {
                'speed': 'slow',
                'stop_count_hint': (2, 3),
                'duration_style': 'long',
            },
            'penalties': {
                'noise': 0.3,
                'crowds': 0.4,
                'walking': 0.3,
                'overpriced': 0.3,
                'awkward_silence': 0.5,
            },
            'budget_weight': 0.4,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 0.2,  # Bars encouraged
                'late_night_penalty_multiplier': 0.1,
            },
            'date_requirements': {
                'evening_only': True,
                'conversation_friendly': True,
            },
        },
        
        'active_date': {
            'label': 'Active Date (Sporty) 🏸',
            'categories_boost': {
                'bowling': 1.9,
                'pool': 1.7,
                'park': 1.5,
                'cafe': 1.3,  # For after
            },
            'categories_penalty': {
                'nightclub': -3.0,
                'bar': -1.0,
                'museum': -0.5,
            },
            'pacing': {
                'speed': 'medium',
                'stop_count_hint': (2, 3),
                'duration_style': 'medium',
            },
            'penalties': {
                'noise': 0.5,
                'crowds': 0.5,
                'walking': 0.1,
                'overpriced': 0.6,
                'awkward_silence': 0.2,  # Activity helps
            },
            'budget_weight': 0.5,
            'open_hours_weight': 0.9,
            'time_safety': {
                'bar_penalty_multiplier': 1.5,
                'late_night_penalty_multiplier': 1.5,
            },
            'date_requirements': {
                'activity_based': True,
                'conversation_friendly': True,  # Still needs talk time
                'casual': True,
            },
            'sport_specific': {
                'intensity_level': 'low',
                'prefer_fun_over_serious': True,
            },
        },
    },
}


def validate_theme(mode, theme):
    """
    Validate that theme is valid for given mode
    
    Args:
        mode: 'today' | 'travel' | 'date'
        theme: theme string or None
        
    Returns:
        bool: True if valid, False otherwise
    """
    if not theme:
        return True  # None is valid (use default)
    
    if mode not in MODES:
        return False
    
    return theme in THEME_PRESETS.get(mode, {})


def get_theme_preset(mode, theme):
    """
    Get theme preset with safe fallback
    
    Args:
        mode: 'today' | 'travel' | 'date'
        theme: theme string or None
        
    Returns:
        dict: theme preset or default preset
    """
    if mode not in THEME_PRESETS:
        mode = 'today'
    
    mode_themes = THEME_PRESETS[mode]
    
    if not theme or theme not in mode_themes:
        # Return first theme as default
        default_theme = list(mode_themes.keys())[0]
        return mode_themes[default_theme]
    
    return mode_themes[theme]


def get_available_themes(mode):
    """Get list of available themes for a mode"""
    if mode not in THEME_PRESETS:
        return []
    
    return [
        {
            'id': theme_id,
            'label': preset['label']
        }
        for theme_id, preset in THEME_PRESETS[mode].items()
    ]