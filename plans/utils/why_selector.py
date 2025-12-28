"""
Why This Works Now - Selection Engine
"""

from nowa.plans.constants import (
    WhyCategory,
    WHY_PHRASES,
    SCORING_FACTOR_TO_CATEGORY,
    MIN_SCORE_TO_SHOW_WHY,
)
from nowa.plans.utils.scoring_breakdown import ScoringBreakdown
import random


class WhySelector:
    """
    Selects appropriate "why this works now" phrase for a stop.
    
    Rules:
    1. Only ONE phrase per stop
    2. Only from predefined templates
    3. Based on dominant scoring factor
    4. Silence > weak justification
    """
    
    @staticmethod
    def select_why(
        breakdown: ScoringBreakdown,
        stop_context: dict,
    ) -> str | None:
        """
        Select why_now phrase based on scoring breakdown.
        
        Args:
            breakdown: ScoringBreakdown with all factors
            stop_context: {
                'is_first': bool,
                'is_last': bool,
                'order': int,
                'previous_stop_has_why': bool,
                'total_why_in_plan': int,
            }
        
        Returns:
            Selected phrase or None
        """
        
        # 1. Get dominant factor
        factor_name, factor_score = breakdown.get_dominant_factor()
        
        if not factor_name:
            return None
        
        # 2. Check if score is strong enough
        if factor_score < MIN_SCORE_TO_SHOW_WHY:
            return None
        
        # 3. Check plan-level limits
        if stop_context['total_why_in_plan'] >= 2:
            return None
        
        # 4. Check adjacency rule (no 2 consecutive "why")
        if stop_context.get('previous_stop_has_why', False):
            return None
        
        # 5. Map factor to category
        category = SCORING_FACTOR_TO_CATEGORY.get(factor_name)
        
        if not category:
            return None
        
        # 6. Get phrases for this category
        phrases = WHY_PHRASES.get(category, [])
        
        if not phrases:
            return None
        
        # 7. Select phrase based on context
        selected_phrase = WhySelector._select_phrase_from_category(
            category=category,
            phrases=phrases,
            stop_context=stop_context,
            factor_score=factor_score,
        )
        
        return selected_phrase
    
    @staticmethod
    def _select_phrase_from_category(
        category: str,
        phrases: list[str],
        stop_context: dict,
        factor_score: float,
    ) -> str:
        """
        Select specific phrase within a category based on context.
        
        Context-aware selection for better fit.
        """
        
        # TIME category
        if category == WhyCategory.TIME:
            # Si factor es crowd_level → "Quiet right now" o "Before it gets busy"
            # Si factor es open_hours y es primer stop → "Just opened"
            # Default → "Good timing"
            if stop_context.get('is_first'):
                return "Just opened"
            return random.choice(["Quiet right now", "Good timing"])
        
        # DISTANCE category
        elif category == WhyCategory.DISTANCE:
            # Si distance muy corta → "Right nearby"
            # Si distance corta → "Close by"
            # Default → "Only a few minutes away"
            if factor_score > 1.5:
                return "Right nearby"
            elif factor_score > 1.0:
                return "Close by"
            return "Only a few minutes away"
        
        # ENERGY category
        elif category == WhyCategory.ENERGY:
            return random.choice(phrases)
        
        # CONTEXT category
        elif category == WhyCategory.CONTEXT:
            # Requeriría info de weather actual
            return random.choice(phrases)
        
        # FIT category
        elif category == WhyCategory.FIT:
            return random.choice(phrases)
        
        # FLOW category
        elif category == WhyCategory.FLOW:
            if stop_context.get('is_first'):
                return "Good way to start"
            elif stop_context.get('is_last'):
                return "Nice place to end"
            return "Natural next step"
        
        # Fallback
        return random.choice(phrases)


class WhyDistributor:
    """
    Decides which stops in a plan get a "why" reason.
    
    Ensures:
    - Max 2 "why" per plan
    - No consecutive stops with "why"
    - Prioritizes most impactful stops
    """
    
    @staticmethod
    def distribute_why_reasons(stops_with_breakdowns: list) -> list:
        """
        Process all stops and assign why_now where appropriate.
        
        Args:
            stops_with_breakdowns: [
                {
                    'stop': Stop instance,
                    'breakdown': ScoringBreakdown,
                },
                ...
            ]
        
        Returns:
            List of stops with why_now populated
        """
        
        why_count = 0
        previous_has_why = False
        
        for i, item in enumerate(stops_with_breakdowns):
            stop = item['stop']
            breakdown = item['breakdown']
            
            # Build context
            context = {
                'is_first': i == 0,
                'is_last': i == len(stops_with_breakdowns) - 1,
                'order': i,
                'previous_stop_has_why': previous_has_why,
                'total_why_in_plan': why_count,
            }
            
            # Select why
            why_now = WhySelector.select_why(breakdown, context)
            
            # Assign
            if why_now:
                stop.why_now = why_now
                stop.score_breakdown = breakdown.to_dict()
                why_count += 1
                previous_has_why = True
            else:
                stop.why_now = None
                previous_has_why = False
        
        return [item['stop'] for item in stops_with_breakdowns]