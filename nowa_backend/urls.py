from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse
from rest_framework import routers
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from plans.views import feature_flags, PlanViewSet, StopFeedbackViewSet, ProfileViewSet, register

router = routers.DefaultRouter()
router.register(r'plans', PlanViewSet, basename='plan')
router.register(r'feedback', StopFeedbackViewSet, basename='feedback')
router.register(r'profiles', ProfileViewSet, basename='profile')

def health_check(request):
    return JsonResponse({'status': 'ok', 'version': '1.0'})

urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', health_check),
    path('api/auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/auth/register/', register, name='register'),
    path('api/feature-flags/', feature_flags, name='feature-flags'),  # READY NUEVO

    path('api/', include(router.urls)),   
]