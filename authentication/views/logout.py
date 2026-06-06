from drf_yasg.utils import swagger_auto_schema
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from django.utils.translation import gettext_lazy as _
from rest_framework import status
from rest_framework.response import Response
from authentication.models.blacklist import BlacklistedAccessToken
from authentication.serializers.logout import LogoutSerializer


class LogoutViewSet(ViewSet):
    @swagger_auto_schema(
        request_body=LogoutSerializer,
        responses={
            205: 'Token has been added to blacklist',
        },
        operation_summary="User logout",
        operation_description="This endpoint allows a user to log out.",
        tags=['0. Autentifikatsiya']
    )
    def logout(self, request, *args, **kwargs):
        serializer = LogoutSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(data={'error': serializer.errors, 'ok': False}, status=status.HTTP_400_BAD_REQUEST)
        refresh_token = serializer.validated_data['refresh_token']
        access_token = serializer.validated_data['access_token']
        token1 = RefreshToken(refresh_token)
        token2 = AccessToken(access_token)
        token1.blacklist()
        obj = BlacklistedAccessToken.objects.create(token=token2)
        obj.save()
        return Response({'message': _('Logged out successfully'), 'ok': True},
                        status=status.HTTP_205_RESET_CONTENT)
