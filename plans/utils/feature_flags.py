"""
Feature flag utilities
"""
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def is_theme_engine_v2_enabled():
    """
    Check if Theme Engine V2 is enabled
    
    Returns:
        bool: True if enabled, False otherwise
    """
    return settings.USE_THEME_ENGINE_V2


def get_active_engine_name():
    """
    Get name of currently active scoring engine
    
    Returns:
        str: 'theme_engine_v2' or 'legacy'
    """
    return 'theme_engine_v2' if is_theme_engine_v2_enabled() else 'legacy'


def log_engine_usage(context):
    """
    Log which engine is being used for debugging
    
    Args:
        context: dict with plan_id, mode, theme, etc.
    """
    engine = get_active_engine_name()
    logger.info(
        f"[{engine.upper()}] Plan generation",
        extra={
            'engine': engine,
            'plan_id': context.get('plan_id'),
            'mode': context.get('mode'),
            'theme': context.get('theme'),
        }
    )