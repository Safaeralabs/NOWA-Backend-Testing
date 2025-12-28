from rest_framework import serializers
from .models import Plan, Stop, Leg, StopFeedback, Profile
from datetime import datetime, time, timedelta
import pytz

class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['id', 'user', 'preferences_json', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class StopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stop
        fields = [
            'id', 'plan', 'order_index', 'place_provider', 'place_id',
            'name', 'lat', 'lng', 'category', 'tags',
            'cluster_id', 'cluster_name',
            'start_time_utc', 'duration_min', 'priority', 'reason_short',
            'is_indoor', 'price_level', 'rating',
            'queue_score', 'crowd_score', 'noise_level',
            'is_tourist_trap', 'local_favorite','photo_reference',
            'closing_time', 'peak_hours',
            'ai_reasoning', 'rank_in_cluster',
            'open_status_json', 'created_at', 'updated_at',# ========== NEW FIELDS (THEME ENGINE V2) ==========
            'planned_daypart',
            'business_status',
            'opening_hours_json',
            'open_status_at_planned_time',
            'open_confidence',
            'open_status_reason',
            'place_types',
            'popularity',
            'why_now', 
        ]
        read_only_fields = ['id', 'created_at', 'updated_at','open_label',]

    def get_open_label(self, obj):
        """Get human-readable open status label"""
        if obj.open_status_at_planned_time is True:
            return "Open"
        elif obj.open_status_at_planned_time is False:
            return "Closed"
        else:
            return "Hours unknown"
        
    def to_representation(self, instance):
        """Include computed fields in response"""
        data = super().to_representation(instance)
        data['open_label'] = self.get_open_label(instance)
        return data


class LegSerializer(serializers.ModelSerializer):
    class Meta:
        model = Leg
        fields = [
            'id', 'plan', 'from_stop', 'to_stop',
            'modes_json', 'recommended_mode',
            'recommended_duration_sec', 'recommended_distance_m',
            'recommended_reason', 'ai_pick_reason', 'travel_warning',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class PlanListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for plan lists"""
    stop_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Plan
        fields = [
            'id', 'user', 'status',
            'start_time_utc', 'end_time_utc',
            'route_quality_score', 'clusters_visited',
            'stop_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']
    
    def get_stop_count(self, obj):
        return obj.stops.count()


class PlanDetailSerializer(serializers.ModelSerializer):
    """Full serializer with stops and legs"""
    stops = StopSerializer(many=True, read_only=True)
    legs = LegSerializer(many=True, read_only=True)
    
    class Meta:
        model = Plan
        fields = [
            'id', 'user', 'status',
            'inputs_json', 'start_time_utc', 'end_time_utc',
            'weather_snapshot_json',
            'route_quality_score', 'total_walking_distance_m',
            'clusters_visited', 'optimization_metadata',
            'stops', 'legs',
            'created_at', 'updated_at',
            # ========== NEW FIELDS (THEME ENGINE V2) ==========
            'theme',
            'budget_feeling',
            'last_error_code',
            'last_error_context',
        ]
        read_only_fields = [
            'id', 'user', 'route_quality_score',
            'total_walking_distance_m', 'clusters_visited',
            'optimization_metadata', 'created_at', 'updated_at'
        ]


class PlanInputSerializer(serializers.Serializer):
    """Input serializer for plan generation (LEGACY NAME)"""
    
    # Location & Time
    city_name = serializers.CharField(max_length=200)
    lat = serializers.FloatField(required=False, allow_null=True)
    lng = serializers.FloatField(required=False, allow_null=True)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    
    # Mode & Mood
    mode = serializers.ChoiceField(
        choices=['today', 'travel', 'date'], 
        default='today' 
    )
    mood = serializers.ChoiceField(
        choices=['cozy', 'curious', 'fun', 'memorable', 'surprise'],
        default='curious'
    )
    
    # Vibe Sliders
    energy = serializers.IntegerField(min_value=0, max_value=3, default=2)
    social = serializers.IntegerField(min_value=0, max_value=3, default=2)
    friction_tolerance = serializers.IntegerField(min_value=0, max_value=3, default=2)
    
    # Budget
    budget = serializers.ChoiceField(
        choices=['cheap', 'normal', 'treat_myself'],
        default='normal'
    )
    
    # Toggles
    avoid = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list
    )
    indoor_ok = serializers.BooleanField(default=True)
    outdoor_ok = serializers.BooleanField(default=True)
    # ========== THEME ENGINE V2 FIELDS ==========
    theme = serializers.CharField(
        max_length=100,
        required=False,
        allow_null=True,
        allow_blank=True
    )
    budget_feeling = serializers.ChoiceField(
        choices=['cheap', 'normal', 'treat_myself'],
        required=False,
        allow_null=True
    )
    when_selection = serializers.ChoiceField(
        choices=['now', 'later_today', 'tonight', 'tomorrow'],
        required=False,
        default='now'
    )
    
    
    def validate(self, attrs):
        """Map when_selection to actual start_time"""
        when = attrs.get('when_selection', 'now')
        timezone_str = attrs.get('timezone', 'Europe/Berlin')
        mode = attrs.get('mode', 'today')
        
        # Get timezone-aware current time
        tz = pytz.timezone(timezone_str)
        now = datetime.now(tz)
        
        # Map selection to start_time
        start_time = self._map_when_to_time(when, mode, now, tz)
        
        # Validate: if mapped time is in the past, default to now
        if start_time < now:
            start_time = now
            attrs['when_selection'] = 'now'
        
        attrs['start_time'] = start_time
        
        # end_time logic (existing)
        if mode == 'today':
            attrs['end_time'] = start_time + timedelta(hours=4)
        elif mode == 'date':
            attrs['end_time'] = start_time + timedelta(hours=5)
        else:  # travel
            attrs['end_time'] = start_time + timedelta(hours=8)
        
        return attrs




    def _map_when_to_time(self, when, mode, now, tz):
            """
            Map user-friendly selection to heuristic start_time
            
            Rules:
            - Now: current time
            - Later today: 17:00 (5 PM)
            - Tonight: 19:30 (7:30 PM)
            - Tomorrow: 11:00 (11 AM)
            
            Adjustments by mode:
            - TODAY: prefer earlier times
            - DATE: prefer evening times
            - TRAVEL: more flexible
            """
            
            if when == 'now':
                return now
            
            elif when == 'later_today':
                if mode == 'today':
                    target_hour = 16  # 4 PM for "today" mode
                else:
                    target_hour = 17  # 5 PM default
                
                target = now.replace(hour=target_hour, minute=0, second=0, microsecond=0)
                return target if target > now else now
            
            elif when == 'tonight':
                if mode == 'date':
                    target_hour = 19
                    target_minute = 30
                else:
                    target_hour = 19
                    target_minute = 0
                
                target = now.replace(
                    hour=target_hour, 
                    minute=target_minute, 
                    second=0, 
                    microsecond=0
                )
                return target if target > now else now
            
            elif when == 'tomorrow':
                if mode == 'today':
                    target_hour = 10  # Earlier for "today" mode
                else:
                    target_hour = 11  # Default 11 AM
                
                tomorrow = now + timedelta(days=1)
                target = tomorrow.replace(
                    hour=target_hour, 
                    minute=0, 
                    second=0, 
                    microsecond=0
                )
                
                # Edge case: near midnight
                if now.hour >= 23:
                    # Use tomorrow morning
                    return target
                
                return target
            
            # Fallback
            return now
# Alias for compatibility
PlanCreateSerializer = PlanInputSerializer


class SwapStopInputSerializer(serializers.Serializer):
    """Serializer for swapping a stop"""
    stop_id = serializers.UUIDField()
    reason = serializers.ChoiceField(
        choices=['dont_like', 'too_expensive', 'weather', 'closed', 'other'],
        default='dont_like'
    )


# Alias for compatibility
SwapStopSerializer = SwapStopInputSerializer


class DelayInputSerializer(serializers.Serializer):
    """Serializer for delay replanning"""
    stop_id = serializers.UUIDField()
    delta_min = serializers.IntegerField(min_value=1)


# Alias for compatibility
DelayReplanSerializer = DelayInputSerializer


class StopFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = StopFeedback
        fields = ['id', 'stop', 'user', 'rating', 'notes', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']