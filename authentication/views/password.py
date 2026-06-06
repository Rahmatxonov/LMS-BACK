from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet
from drf_yasg.utils import swagger_auto_schema
from authentication.models.user import User
from authentication.serializers.password import ChangePasswordSerializer, AdminResetPasswordSerializer
from django.utils.translation import gettext_lazy as _

class PasswordViewSet(ViewSet):
    
    @swagger_auto_schema(
        request_body=ChangePasswordSerializer,
        responses={200: 'Password changed successfully'},
        operation_summary="Change own password",
        tags=['0. Autentifikatsiya']
    )
    def change_password(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            if not user.check_password(serializer.validated_data['old_password']):
                return Response({"error": _("Old password is incorrect")}, status=status.HTTP_400_BAD_REQUEST)
            
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            return Response({"message": _("Password updated successfully")}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @swagger_auto_schema(
        request_body=AdminResetPasswordSerializer,
        responses={200: 'User password reset successfully'},
        operation_summary="Reset user password (Admin only)",
        tags=['1. Admin Panel']
    )
    def admin_reset_password(self, request):
        if not request.user.is_authenticated or request.user.role not in [1, 2]:
            return Response({"error": _("Permission denied")}, status=status.HTTP_403_FORBIDDEN)
            
        serializer = AdminResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            user_id = serializer.validated_data['user_id']
            new_password = serializer.validated_data['new_password']
            
            try:
                user = User.objects.get(id=user_id)
                user.set_password(new_password)
                user.save()
                return Response({"message": _("User password reset successfully")}, status=status.HTTP_200_OK)
            except User.DoesNotExist:
                return Response({"error": _("User not found")}, status=status.HTTP_404_NOT_FOUND)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
