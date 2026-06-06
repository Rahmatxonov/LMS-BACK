from django.urls import path
from authentication.views.logout import LogoutViewSet

urlpatterns = [
    path('logout/', LogoutViewSet.as_view({'post': 'logout'}), name='logout'),
]