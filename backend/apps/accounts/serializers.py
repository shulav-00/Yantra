from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from .roles import Role
from .services import register_customer, has_role

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "roles")
        read_only_fields = ("id", "username", "email", "roles")

    def get_roles(self, user) -> list[str]:
        return [role.value for role in Role if has_role(user, role)]


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password")

    def validate(self, attrs):
        forbidden = set(self.initial_data) - set(self.fields)
        if forbidden:
            raise serializers.ValidationError("Unexpected registration fields.")
        candidate = User(username=attrs["username"], email=attrs["email"])
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs

    def create(self, validated_data):
        try:
            return register_customer(**validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError({"username": "Username unavailable."}) from exc


class RoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=[Role.CUSTOMER.value, Role.FOOD_TRUCK_OWNER.value])


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def save(self, **kwargs):
        try:
            token = RefreshToken(self.validated_data["refresh"])
            if str(token["user_id"]) != str(self.context["request"].user.pk):
                raise serializers.ValidationError("Invalid refresh token.")
            token.blacklist()
        except TokenError as exc:
            raise serializers.ValidationError("Invalid or expired refresh token.") from exc
