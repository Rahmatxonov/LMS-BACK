from django.urls import path
from authentication.views.login import LoginViewSet

urlpatterns = [
    path('login/', LoginViewSet.as_view({'post': 'login'}), name='login'),
]