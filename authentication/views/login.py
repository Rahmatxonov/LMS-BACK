from drf_yasg.utils import swagger_auto_schema
from rest_framework_simplejwt.tokens import RefreshToken
from authentication.models.user import User
from django.utils.translation import gettext_lazy as _
from rest_framework import status
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet
from authentication.serializers.login import LoginSerializer


class LoginViewSet(ViewSet):
    @swagger_auto_schema(
        request_body=LoginSerializer,
        responses={
            200: LoginSerializer(),
        },
        operation_summary="Log in a user",
        operation_description=(
                "Allows a user to log in by providing their email and password. "
                "If the credentials are valid, the user is authenticated and logged in."
        ),
        tags=['0. Autentifikatsiya']
    )
    def login(self, request, *args, **kwargs):
        email = request.data.get('email')
        password = request.data.get('password')
        
        user = User.objects.filter(email=email).first()
        if user is None:
            return Response(data={"error": _("Email or Password is incorrect")},
                            status=status.HTTP_400_BAD_REQUEST)
        if not user.check_password(password):
            return Response(data={"error": _("Email or Password is incorrect")},
                            status=status.HTTP_400_BAD_REQUEST)
        refresh_token = RefreshToken.for_user(user)
        access_token = refresh_token.access_token
        access_token['role'] = user.role
        access_token['email'] = user.email
        access_token['first_name'] = user.first_name
        access_token['last_name'] = user.last_name
        return Response(
            data={
                "refresh_token": str(refresh_token),
                "access_token": str(access_token)
            }, status=status.HTTP_200_OK
        )