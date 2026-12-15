from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter, OpenApiTypes
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .permissions import IsPlatformAdmin
from .serializers import RegistrationSerializer, UserSerializer, RoleSerializer, LogoutSerializer
from .services import assign_role, revoke_role

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "registration"
    serializer_class = RegistrationSerializer

    @extend_schema(request=RegistrationSerializer, responses={201: UserSerializer})
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "refresh"


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class UserListView(generics.ListAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = UserSerializer
    queryset = User.objects.order_by("pk").prefetch_related("groups")

    from rest_framework.pagination import PageNumberPagination

    class Pagination(PageNumberPagination):
        page_size = 50

    pagination_class = Pagination


class UserDetailView(generics.RetrieveAPIView):
    permission_classes = [IsPlatformAdmin]
    serializer_class = UserSerializer
    queryset = User.objects.all()


class UserRoleView(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(request=RoleSerializer, responses=UserSerializer)
    def post(self, request, pk):
        return self._change(request, pk, assign_role)

    @extend_schema(request=RoleSerializer, responses=UserSerializer)
    def delete(self, request, pk):
        return self._change(request, pk, revoke_role)

    def _change(self, request, pk, operation):
        user = get_object_or_404(User, pk=pk)
        serializer = RoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        operation(actor=request.user, user=user, role=serializer.validated_data["role"])
        return Response(UserSerializer(user).data)
