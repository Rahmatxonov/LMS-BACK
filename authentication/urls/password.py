from django.urls import path
from authentication.views.password import PasswordViewSet

urlpatterns = [
    path('change-password/', PasswordViewSet.as_view({'post': 'change_password'}), name='change-password'),
    path('admin-reset-password/', PasswordViewSet.as_view({'post': 'admin_reset_password'}), name='admin-reset-password'),
]
