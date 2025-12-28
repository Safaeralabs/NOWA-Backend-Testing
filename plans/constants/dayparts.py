"""
Time-of-day (daypart) definitions and utilities
"""
from datetime import datetime, time

DAYPARTS = {
    'morning': {'start': time(6, 0), 'end': time(11, 0)},
    'midday': {'start': time(11, 0), 'end': time(15, 30)},
    'afternoon': {'start': time(15, 30), 'end': time(18, 30)},
    'evening': {'start': time(18, 30), 'end': time(22, 30)},
    'late': {'start': time(22, 30), 'end': time(2, 0)},  # Wraps midnight
}


def get_daypart(dt_local):
    """
    Get daypart for a given local datetime
    
    Args:
        dt_local: datetime object in local timezone
        
    Returns:
        str: 'morning' | 'midday' | 'afternoon' | 'evening' | 'late'
    """
    hour = dt_local.hour
    minute = dt_local.minute
    time_val = hour + minute / 60.0
    
    if 6 <= time_val < 11:
        return 'morning'
    elif 11 <= time_val < 15.5:
        return 'midday'
    elif 15.5 <= time_val < 18.5:
        return 'afternoon'
    elif 18.5 <= time_val < 22.5:
        return 'evening'
    else:
        return 'late'


def get_daypart_label(daypart):
    """Get human-readable label for daypart"""
    labels = {
        'morning': 'Morning (6am-11am)',
        'midday': 'Midday (11am-3:30pm)',
        'afternoon': 'Afternoon (3:30pm-6:30pm)',
        'evening': 'Evening (6:30pm-10:30pm)',
        'late': 'Late Night (10:30pm-2am)',
    }
    return labels.get(daypart, daypart)