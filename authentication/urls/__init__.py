from django.urls import path, include

urlpatterns = [
    path('', include('authentication.urls.login')),
    path('', include('authentication.urls.logout')),
    path('', include('authentication.urls.password'))
]