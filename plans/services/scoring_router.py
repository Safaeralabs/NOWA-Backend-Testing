"""
Routes scoring requests to correct engine based on feature flags
"""
from django.conf import settings
from plans.utils.feature_flags import is_theme_engine_v2_enabled, log_engine_usage
import logging

logger = logging.getLogger(__name__)


def score_candidates(candidates, context):
    """
    Score candidates using active engine
    
    Args:
        candidates: list of place candidates
        context: dict with scoring context:
            - plan_id
            - mode
            - theme (optional)
            - current_stop (for swaps)
            - prev_stop (optional)
            - next_stop (optional)
            - constraints (optional)
            - dt_local (for V2)
            - duration_min (for V2)
            - daypart (for V2)
            - budget_feeling (for V2)
            - avoid_list (for V2)
        
    Returns:
        list: candidates with scores, or best candidate dict (for swaps)
    """
    log_engine_usage(context)
    
    if is_theme_engine_v2_enabled():
        # Use new Theme Engine V2
        from plans.services.engines.scoring_engine import score_candidate_for_slot, normalize_place
        
        scored = []
        for candidate in candidates:
            # Normalize if needed
            if not hasattr(candidate, 'place_id'):
                candidate = normalize_place(candidate)
            
            score = score_candidate_for_slot(candidate, context)
            scored.append((candidate, score))
        
        # Sort by score descending
        scored.sort(key=lambda x: x[1], reverse=True)
        
        return scored
    else:
        # Use legacy SwapScoringEngine
        from plans.utils.swap_scoring import SwapScoringEngine
        
        engine = SwapScoringEngine()
        
        # For swaps, use the existing interface
        if context.get('current_stop'):
            best = engine.score_candidates(
                candidates=candidates,
                current_stop=context.get('current_stop'),
                prev_stop=context.get('prev_stop'),
                next_stop=context.get('next_stop'),
                constraints=context.get('constraints', {})
            )
            return best  # Returns single best candidate
        else:
            # For generation, simple scoring
            scored = []
            for candidate in candidates:
                score = engine._score_candidate(
                    candidate=candidate,
                    current_stop=None,
                    prev_stop=context.get('prev_stop'),
                    next_stop=None,
                    constraints=context.get('constraints', {})
                )
                scored.append((candidate, score))
            
            scored.sort(key=lambda x: x[1], reverse=True)
            return scored


def score_swap_candidates(candidates, current_stop, prev_stop=None, next_stop=None, constraints=None, context=None):
    """
    Specialized function for swap scoring
    
    Args:
        candidates: list of replacement candidates
        current_stop: Stop object being replaced
        prev_stop: previous Stop object (optional)
        next_stop: next Stop object (optional)
        constraints: dict with constraints (max_price_level, category, etc.)
        context: additional context for V2 (dt_local, daypart, etc.)
        
    Returns:
        dict: best candidate or None
    """
    if is_theme_engine_v2_enabled():
        # Use V2 with time/budget awareness
        from plans.services.engines.scoring_engine import score_candidate_for_slot, normalize_place
        
        # Build context for V2
        slot_ctx = context or {}
        slot_ctx.update({
            'current_stop': current_stop,
            'prev_stop': prev_stop,
            'next_stop': next_stop,
            'constraints': constraints or {},
        })
        
        scored = []
        for candidate in candidates:
            if not hasattr(candidate, 'place_id'):
                candidate = normalize_place(candidate)
            
            score = score_candidate_for_slot(candidate, slot_ctx)
            scored.append((candidate, score))
        
        if not scored:
            return None
        
        scored.sort(key=lambda x: x[1], reverse=True)
        best = scored[0]
        
        logger.info(f"[V2] Best swap candidate: {best[0].name} (score: {best[1]:.2f})")
        
        # Return as dict for compatibility
        return {
            'place_id': best[0].place_id,
            'name': best[0].name,
            'lat': best[0].lat,
            'lng': best[0].lng,
            'rating': best[0].rating,
            'price_level': best[0].price_level,
            'category': best[0].category,
        }
    else:
        # Use legacy engine
        from plans.utils.swap_scoring import SwapScoringEngine
        
        engine = SwapScoringEngine()
        return engine.score_candidates(
            candidates=candidates,
            current_stop=current_stop,
            prev_stop=prev_stop,
            next_stop=next_stop,
            constraints=constraints or {}
        )


def validate_theme(mode, theme):
    """
    Validate theme selection
    
    Args:
        mode: 'today' | 'travel' | 'date'
        theme: theme string or None
        
    Returns:
        bool: True if valid or V2 disabled
    """
    if not is_theme_engine_v2_enabled():
        return True  # Skip validation if V2 disabled
    
    from plans.constants.themes import validate_theme as v2_validate
    return v2_validate(mode, theme)


def get_available_themes(mode):
    """
    Get available themes for mode
    
    Args:
        mode: 'today' | 'travel' | 'date'
        
    Returns:
        list: available themes or empty list if V2 disabled
    """
    if not is_theme_engine_v2_enabled():
        return []  # No themes if V2 disabled
    
    from plans.constants.themes import get_available_themes as v2_get_themes
    return v2_get_themes(mode)