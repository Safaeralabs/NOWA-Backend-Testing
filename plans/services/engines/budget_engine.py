"""
Budget-aware scoring logic
"""
import logging

logger = logging.getLogger(__name__)


def budget_match_score(price_level, budget_feeling):
    """
    Calculate score based on price_level vs budget preference
    
    Args:
        price_level: int 0-4 from Google Places (None if unknown)
        budget_feeling: 'cheap' | 'normal' | 'treat_myself'
        
    Returns:
        float: score modifier
    """
    if price_level is None:
        return -0.2
    
    mappings = {
        'cheap': {
            'prefer': [0, 1],
            'allow': [2],
            'penalize': [3, 4],
        },
        'normal': {
            'prefer': [1, 2],
            'allow': [0, 3],
            'penalize': [4],
        },
        'treat_myself': {
            'prefer': [2, 3],
            'allow': [1, 4],
            'penalize': [0],
        },
    }
    
    mapping = mappings.get(budget_feeling, mappings['normal'])
    
    if price_level in mapping['prefer']:
        return 1.0
    elif price_level in mapping['allow']:
        return 0.3
    elif price_level in mapping['penalize']:
        if budget_feeling == 'treat_myself' and price_level == 0:
            return -0.3
        return -1.0
    
    return 0.0


def overpriced_penalty(price_level, avoid_list):
    """
    Extra penalty if user wants to avoid overpriced places
    
    Args:
        price_level: int 0-4 (None if unknown)
        avoid_list: list of strings like ['overpriced', 'crowds', ...]
        
    Returns:
        float: penalty (negative number)
    """
    if not avoid_list or 'overpriced' not in avoid_list:
        return 0.0
    
    if price_level is None:
        return 0.0
    
    if price_level >= 3:
        return -1.5
    
    return 0.0


def get_budget_label(price_level):
    """
    Get human-readable budget label
    
    Args:
        price_level: int 0-4 or None
        
    Returns:
        str: label like "Free", "$", "$$", etc.
    """
    if price_level is None:
        return "Price unknown"
    
    labels = {
        0: "Free",
        1: "$",
        2: "$$",
        3: "$$$",
        4: "$$$$",
    }
    
    return labels.get(price_level, "?")