"""
Why This Works Now - Constants
"""

# Categorías (mutuamente exclusivas)
class WhyCategory:
    TIME = 'time'
    DISTANCE = 'distance'
    ENERGY = 'energy'
    CONTEXT = 'context'
    FIT = 'fit'
    FLOW = 'flow'

# Frases permitidas por categoría
WHY_PHRASES = {
    WhyCategory.TIME: [
        "Quiet right now",
        "Just opened",
        "Good timing",
        "Before it gets busy",
    ],
    WhyCategory.DISTANCE: [
        "Close by",
        "Only a few minutes away",
        "Easy walk from here",
        "Right nearby",
    ],
    WhyCategory.ENERGY: [
        "Low effort",
        "Easy pace",
        "Nothing intense",
        "Easy to leave",
    ],
    WhyCategory.CONTEXT: [
        "Good indoors right now",
        "Nice for this weather",
        "Sheltered option",
        "Comfortable today",
    ],
    WhyCategory.FIT: [
        "Good for conversation",
        "Feels local",
        "Relaxed vibe",
        "Easygoing spot",
    ],
    WhyCategory.FLOW: [
        "Good way to start",
        "Natural next step",
        "Nice place to end",
        "Smooth follow-up",
    ],
}

# Mapeo: factor de scoring → categoría
SCORING_FACTOR_TO_CATEGORY = {
    'open_hours_score': WhyCategory.TIME,
    'daypart_score': WhyCategory.TIME,
    'crowd_level_score': WhyCategory.TIME,
    
    'distance_score': WhyCategory.DISTANCE,
    'travel_time_score': WhyCategory.DISTANCE,
    
    'energy_match_score': WhyCategory.ENERGY,
    'friction_score': WhyCategory.ENERGY,
    
    'weather_score': WhyCategory.CONTEXT,
    'indoor_outdoor_score': WhyCategory.CONTEXT,
    
    'mode_theme_score': WhyCategory.FIT,
    'mood_score': WhyCategory.FIT,
    'vibe_score': WhyCategory.FIT,
    
    'position_score': WhyCategory.FLOW,
    'sequence_score': WhyCategory.FLOW,
}

# Thresholds
MIN_SCORE_TO_SHOW_WHY = 0.5  # Factor debe contribuir al menos 0.5
MAX_WHY_REASONS_PER_PLAN = 2  # Máximo 2 "why" en todo el plan