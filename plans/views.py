from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .tasks import generate_plan_task, swap_stop_task, delay_replan_task

from .models import Plan, Stop, StopFeedback, Profile
from .serializers import (
    PlanListSerializer, PlanDetailSerializer, PlanCreateSerializer,
    SwapStopInputSerializer, DelayInputSerializer,
    StopFeedbackSerializer, ProfileSerializer
)


from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken


from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from plans.utils.feature_flags import is_theme_engine_v2_enabled
from plans.services.scoring_router import get_available_themes


class ProfileViewSet(viewsets.ModelViewSet):
    serializer_class = ProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Profile.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PlanViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Plan.objects.filter(user=self.request.user).prefetch_related(
            'stops', 'legs', 'legs__from_stop', 'legs__to_stop'
        )
    
    def get_serializer_class(self):
        if self.action == 'list':
            return PlanListSerializer
        return PlanDetailSerializer
    
    def retrieve(self, request, pk=None):
        plan = self.get_object()
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def generate(self, request):
        """
        Generate a new plan
        
        Body (JSON):
        {
            "city_name": "Munich",
            "mode": "today|date|travel",
            "mood": "curious",
            "energy": 2,
            "social": 2,
            "friction_tolerance": 2,
            "budget": "normal",
            "theme": "local_hidden_gems",
            "budget_feeling": "splurge",
            "when_selection": "now|later_today|tonight|tomorrow",  // ✅ NEW (optional)
            "lat": 48.1351,  // optional
            "lng": 11.5820   // optional
        }
        """
        print("🔵 1. Generate endpoint called")
        
        serializer = PlanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        print("🔵 2. Serializer valid")
        
        data = serializer.validated_data
        
        # ✅ Serializer ya calculó start_time/end_time from when_selection
        
        # Prepare inputs JSON - ALL data goes here
        inputs_json = {
            'city_name': data.get('city_name'),
            'start_time': data.get('start_time').isoformat() if data.get('start_time') else None,
            'end_time': data.get('end_time').isoformat() if data.get('end_time') else None,
            'mode': data.get('mode', 'travel'),
            'mood': data.get('mood', 'curious'),
            'energy': data.get('energy', 2),
            'social': data.get('social', 2),
            'friction_tolerance': data.get('friction_tolerance', 2),
            'budget': data.get('budget', 'normal'),
            'avoid': data.get('avoid', []),
            'indoor_ok': data.get('indoor_ok', True),
            'outdoor_ok': data.get('outdoor_ok', True),
            'duration_hours': (data.get('end_time') - data.get('start_time')).total_seconds() / 3600 if data.get('end_time') and data.get('start_time') else 4,
            # Theme Engine V2
            'theme': data.get('theme'),
            'budget_feeling': data.get('budget_feeling'),
            # ✅ NEW: When selection (for tracking/analytics)
            'when_selection': data.get('when_selection', 'now'),
        }
        
        # Add current_location if provided
        if data.get('lat') and data.get('lng'):
            inputs_json['current_location'] = {
                'lat': float(data.get('lat')),
                'lng': float(data.get('lng'))
            }
        
        print("🔵 3. inputs_json created")
        print(f"🔵 4. theme: {inputs_json.get('theme')}")
        print(f"🔵 5. when_selection: {inputs_json.get('when_selection')}")  # ✅ NEW
        print(f"🔵 6. start_time: {inputs_json.get('start_time')}")  # ✅ Mapped time
        
        # Create plan - ONLY model fields here
        plan = Plan.objects.create(
            user=request.user,
            status='building',
            start_time_utc=data.get('start_time'),
            end_time_utc=data.get('end_time'),
            inputs_json=inputs_json
        )
        
        print(f"🔵 7. Plan created: {plan.id}")
        
        # Trigger async task
        generate_plan_task.delay(str(plan.id))
        
        print(f"🔵 8. Task triggered for plan {plan.id}")
        
        return Response({
            'plan_id': str(plan.id),
            'status': 'building',
            'when': data.get('when_selection', 'now')  # ✅ Return selection
        }, status=status.HTTP_202_ACCEPTED)
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start an active plan"""
        plan = self.get_object()
        
        if plan.status != 'ready':
            return Response(
                {'error': 'Plan must be ready to start'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.status = 'active'
        plan.save()
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], url_path='swap-stop')
    def swap_stop(self, request, pk=None):
        """Swap/replace a stop"""
        plan = self.get_object()
        serializer = SwapStopInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        stop_id = serializer.validated_data['stop_id']
        reason = serializer.validated_data['reason']
        
        stop = get_object_or_404(Stop, id=stop_id, plan=plan)
        
        plan.status = 'swapping'
        plan.save()
        
        # Trigger async task
        swap_stop_task.delay(str(plan.id), str(stop_id), reason)
        
        return Response(
            {
                'plan_id': str(plan.id),
                'status': 'swapping',
                'message': 'Swapping stop. Poll /plans/{id} for updates.'
            },
            status=status.HTTP_202_ACCEPTED
        )
    
    @action(detail=True, methods=['post'])
    def delay(self, request, pk=None):
        """Handle 'I stayed longer'"""
        plan = self.get_object()
        serializer = DelayInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        stop_id = serializer.validated_data['stop_id']
        delta_min = serializer.validated_data['delta_min']
        
        stop = get_object_or_404(Stop, id=stop_id, plan=plan)
        
        plan.status = 'building'
        plan.save()
        
        # Trigger async task
        delay_replan_task.delay(str(plan.id), str(stop_id), delta_min)
        
        return Response(
            {
                'plan_id': str(plan.id),
                'status': 'building',
                'message': 'Replanning schedule. Poll /plans/{id} for updates.'
            },
            status=status.HTTP_202_ACCEPTED
        )
    
    @action(detail=True, methods=['post'])
    def pause(self, request, pk=None):
        """Pause an active plan"""
        plan = self.get_object()
        
        if plan.status != 'active':
            return Response(
                {'error': 'Can only pause active plans'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.status = 'paused'
        plan.save()
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def resume(self, request, pk=None):
        """Resume a paused plan"""
        plan = self.get_object()
        
        if plan.status != 'paused':
            return Response(
                {'error': 'Can only resume paused plans'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.status = 'active'
        plan.save()
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Mark plan as completed"""
        plan = self.get_object()
        plan.status = 'completed'
        plan.save()
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        """Archive a completed plan"""
        plan = self.get_object()
        plan.status = 'archived'
        plan.save()
        
        return Response({'status': 'archived'})
    
    @action(detail=True, methods=['post'])
    def remove_stop(self, request, pk=None):
        """Remove a stop from the plan"""
        plan = self.get_object()
        stop_id = request.data.get('stop_id')
        
        stop = get_object_or_404(Stop, id=stop_id, plan=plan)
        stop.delete()
        
        # Reorder remaining stops
        remaining_stops = plan.stops.all().order_by('order_index')
        for i, s in enumerate(remaining_stops):
            s.order_index = i
            s.save()
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def adjust_duration(self, request, pk=None):
        """Adjust stop duration"""
        plan = self.get_object()
        stop_id = request.data.get('stop_id')
        new_duration = request.data.get('duration_min')
        
        stop = get_object_or_404(Stop, id=stop_id, plan=plan)
        stop.duration_min = new_duration
        stop.save()
        
        # TODO: Recalculate subsequent stop times
        
        serializer = PlanDetailSerializer(plan)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def lock_confidence(self, request, pk=None):
        """Lock plan to prevent further swaps (user requested)"""
        plan = self.get_object()
        
        if plan.status not in ['active', 'ready']:
            return Response(
                {'error': 'Plan must be active or ready to lock'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        plan.confidence_locked = True
        plan.confidence_locked_at = timezone.now()
        plan.save()
        
        return Response({
            'message': 'Plan locked - no more suggestions',
            'confidence_locked': True
        })
    
    @action(detail=True, methods=['post'])
    def unlock_confidence(self, request, pk=None):
        """Unlock plan to allow swaps again"""
        plan = self.get_object()
        
        plan.confidence_locked = False
        plan.confidence_locked_at = None
        plan.save()
        
        return Response({
            'message': 'Plan unlocked',
            'confidence_locked': False
        })
    
    @action(detail=True, methods=['post'])
    def undo_swap(self, request, pk=None):
        """Undo last swap for a stop"""
        plan = self.get_object()
        stop_id = request.data.get('stop_id')
        
        if not stop_id:
            return Response(
                {'error': 'stop_id required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            stop = Stop.objects.get(id=stop_id, plan=plan)
        except Stop.DoesNotExist:
            return Response(
                {'error': 'Stop not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if not stop.previous_stop_data:
            return Response(
                {'error': 'No previous state to restore'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Mark plan as swapping
        plan.status = 'swapping'
        plan.save()
        
        # Trigger async undo task
        from .tasks import undo_swap_task
        undo_swap_task.delay(str(plan.id), str(stop_id))
        
        return Response({
            'message': 'Undoing swap...',
            'status': 'swapping'
        })


class StopFeedbackViewSet(viewsets.ModelViewSet):
    serializer_class = StopFeedbackSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return StopFeedback.objects.filter(
            stop__plan__user=self.request.user
        )
    
    def perform_create(self, serializer):
        stop_id = self.request.data.get('stop')
        stop = get_object_or_404(
            Stop,
            id=stop_id,
            plan__user=self.request.user
        )
        serializer.save(user=self.request.user)


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    """Register a new user"""
    username = request.data.get('username')
    email = request.data.get('email')
    password = request.data.get('password')
    
    # Validations
    if not username or not email or not password:
        return Response(
            {'error': 'Username, email and password are required'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if len(password) < 8:
        return Response(
            {'error': 'Password must be at least 8 characters'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if User.objects.filter(username=username).exists():
        return Response(
            {'error': 'Username already exists'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if User.objects.filter(email=email).exists():
        return Response(
            {'error': 'Email already exists'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Create user
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password
    )
    
    # Generate tokens
    refresh = RefreshToken.for_user(user)
    
    return Response(
        {
            'message': 'User created successfully',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email
            },
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        },
        status=status.HTTP_201_CREATED
    )

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def feature_flags(request):
    """
    Get active feature flags
    
    Returns available features and configurations
    """
    mode = request.GET.get('mode', 'today')
    
    return Response({
        'theme_engine_v2': is_theme_engine_v2_enabled(),
        'available_themes': get_available_themes(mode) if is_theme_engine_v2_enabled() else [],
        'features': {
            'themes': is_theme_engine_v2_enabled(),
            'budget_matching': is_theme_engine_v2_enabled(),
            'opening_hours': is_theme_engine_v2_enabled(),
            'daypart_awareness': is_theme_engine_v2_enabled(),
        }
    })