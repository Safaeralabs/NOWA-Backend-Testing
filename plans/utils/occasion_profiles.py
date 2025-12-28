"""
Occasion Profiles - Internal decision brains for different contexts
These are NEVER shown to the user - they are internal scoring weights
"""

class OccasionProfile:
    """
    Defines how NOWA should rank and select places for a specific occasion
    """
    def __init__(self, name, weights, category_penalties, rules):
        self.name = name
        self.weights = weights                    # Attribute weights for scoring
        self.category_penalties = category_penalties  # Category-specific adjustments
        self.rules = rules                        # Special rules and constraints
    
    def __repr__(self):
        return f"OccasionProfile({self.name})"


# ============================================================================
# DATE PROFILES
# ============================================================================

DATE_FIRST = OccasionProfile(
    name='date_first',
    weights={
        'date_friendly': 3.0,         # CRITICAL - must be date-appropriate
        'conversation_quality': 2.5,  # VERY IMPORTANT - need to talk
        'exit_safety': 2.0,           # IMPORTANT - easy to leave if awkward
        'flexible_duration': 1.5,     # IMPORTANT - no time pressure
        'chemistry_risk': -2.0,       # AVOID - trapped if chemistry fails
        'noise_level': -1.5,          # AVOID - can't hear each other
        'long_commitment': -2.0,      # AVOID - too much pressure
    },
    category_penalties={
        'restaurant': -0.3,  # Too committed for first date
        'activity': -0.5,    # Can't talk during activities
        'bar': -0.4,         # Too noisy, too casual
        'entertainment': -0.5,  # Cinema/theater = no conversation
    },
    rules={
        'first_stop_categories': ['cafe', 'park', 'viewpoint', 'dessert'],
        'avoid_first_stop': ['restaurant', 'activity', 'bar'],
        'last_stop_categories': ['cafe', 'park', 'dessert'],
        'max_duration_first_stop': 45,   # Keep first stop short
        'max_stops': 3,                   # Don't overschedule
        'prefer_walkable': True,          # Easy transitions
        'require_exit_safety': True,      # All stops must have easy exit
    }
)

DATE_ESTABLISHED = OccasionProfile(
    name='date_established',
    weights={
        'date_friendly': 2.0,
        'conversation_quality': 1.5,
        'exit_safety': 0.5,           # Less critical
        'flexible_duration': 0.8,
        'chemistry_risk': -0.5,       # Less worried
        'noise_level': -0.8,
    },
    category_penalties={
        'activity': -0.2,    # Some activities OK now
        'bar': 0.0,          # Bars are fine
    },
    rules={
        'first_stop_categories': ['cafe', 'restaurant', 'park'],
        'last_stop_categories': ['restaurant', 'bar', 'viewpoint', 'dessert'],
        'max_stops': 4,
        'allow_longer_commitments': True,
    }
)

# ============================================================================
# TRAVEL PROFILE
# ============================================================================

TRAVEL_DISCOVERY = OccasionProfile(
    name='travel_discovery',
    weights={
        'rating': 2.0,                # Prioritize highly-rated places
        'flexible_duration': 0.5,
        'noise_level': -0.3,
    },
    category_penalties={
        'landmark': 0.5,     # Boost landmarks
        'viewpoint': 0.4,    # Boost viewpoints
        'museum': 0.3,       # Boost museums
        'park': 0.2,         # Boost parks
        'cafe': -0.2,        # De-prioritize cafes (can do at home)
    },
    rules={
        'max_stops': 6,
        'optimize_geography': True,   # Minimize backtracking
        'max_walking_km': 5,
        'prefer_iconic': True,
        'avoid_queues': True,
    }
)

# ============================================================================
# SOLO PROFILE
# ============================================================================

SOLO_REFLECTIVE = OccasionProfile(
    name='solo_reflective',
    weights={
        'solo_friendly': 2.5,         # CRITICAL - must be comfortable alone
        'conversation_quality': -1.0,  # We DON'T want forced conversation
        'noise_level': -2.0,          # AVOID noise - want peace
        'flexible_duration': 2.0,     # Very important - no schedule pressure
        'exit_safety': 1.5,
    },
    category_penalties={
        'bar': -0.8,         # Uncomfortable alone
        'activity': -0.6,    # Often group-oriented
        'restaurant': -0.4,  # Can be awkward alone
        'entertainment': -0.5,
    },
    rules={
        'first_stop_categories': ['cafe', 'park', 'bookstore', 'museum'],
        'prefer_quiet': True,
        'max_stops': 4,              # Don't overschedule
        'allow_pauses': True,        # Include micro-recovery moments
        'prefer_contemplative': True,
    }
)

# ============================================================================
# FRIENDS PROFILE
# ============================================================================

FRIENDS_FLEXIBLE = OccasionProfile(
    name='friends_flexible',
    weights={
        'group_friendly': 2.0,
        'flexible_duration': 1.5,     # Plans change with friends
        'noise_level': 0.5,           # Noise is OK - part of fun
        'exit_safety': 1.0,
        'conversation_quality': 1.2,
    },
    category_penalties={
        'restaurant': 0.3,   # Boost restaurants
        'bar': 0.4,          # Boost bars
        'activity': 0.2,     # Boost activities
        'cafe': 0.2,
        'museum': -0.3,      # De-prioritize - less fun in groups
        'bookstore': -0.5,   # Not group-friendly
    },
    rules={
        'prefer_food_drinks': True,
        'max_stops': 5,
        'allow_spontaneous': True,
        'flexible_timing': True,
    }
)

# ============================================================================
# SPECIAL OCCASION PROFILE
# ============================================================================

SPECIAL_MOMENT = OccasionProfile(
    name='special_moment',
    weights={
        'rating': 2.0,           # Only the best
        'flexible_duration': 0.8,
    },
    category_penalties={
        'viewpoint': 0.4,    # Boost memorable spots
        'landmark': 0.3,
        'restaurant': 0.3,   # Special meal
    },
    rules={
        'max_stops': 4,              # Quality over quantity
        'prefer_unique': True,
        'allow_splurge': True,       # Price less important
        'require_high_rating': True,  # Minimum 4.0 rating
    }
)

# ============================================================================
# OCCASION MAPPER - Maps visible modes to internal profiles
# ============================================================================

def get_occasion_profile(mode, inputs):
    """
    Map user's visible mode choice to internal occasion profile
    Can infer variations based on other inputs
    
    Args:
        mode: str - 'today', 'travel', or 'date'
        inputs: dict - all user inputs
    
    Returns:
        OccasionProfile instance
    """
    if mode == 'today':
        # Infer based on social level
        social = inputs.get('social', 1)
        
        if social >= 2:
            # Social person → friends mode
            return FRIENDS_FLEXIBLE
        else:
            # Low social → solo reflective
            return SOLO_REFLECTIVE
    
    elif mode == 'travel':
        return TRAVEL_DISCOVERY
    
    elif mode == 'date':
        # TODO: In future, detect if established relationship
        # For now, always use safe first date profile
        return DATE_FIRST
    
    # Fallback
    return SOLO_REFLECTIVE


def get_all_profiles():
    """Get all available occasion profiles"""
    return {
        'date_first': DATE_FIRST,
        'date_established': DATE_ESTABLISHED,
        'travel_discovery': TRAVEL_DISCOVERY,
        'solo_reflective': SOLO_REFLECTIVE,
        'friends_flexible': FRIENDS_FLEXIBLE,
        'special_moment': SPECIAL_MOMENT,
    }