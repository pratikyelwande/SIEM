from django.contrib import auth
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.db.models import F
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .auth import SignInThrottle
from .models import User


class Credentials(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        max_length=256, trim_whitespace=False, write_only=True
    )

    def validate_email(self, value):
        return value.lower()


class Signup(Credentials):
    name = serializers.CharField(min_length=2, max_length=100)

    def validate(self, attrs):
        validate_password(
            attrs["password"], User(email=attrs["email"], name=attrs["name"])
        )
        return attrs


def profile(user):
    return {
        "user": {
            "id": user.pk,
            "name": user.name,
            "email": user.email,
            "memberships": list(
                user.memberships.order_by("workspace_id").values(
                    "workspace_id", "role", name=F("workspace__name")
                )
            ),
        }
    }


@never_cache
@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    return Response({"csrfToken": get_token(request)})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([SignInThrottle])
@csrf_protect
def signup(request):
    form = Signup(data=request.data)
    form.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            User.objects.create_user(**form.validated_data)
    except IntegrityError:
        return Response({"detail": "Cannot register this address."}, status=409)
    return Response({"detail": "Account created."}, status=201)


@never_cache
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([SignInThrottle])
@csrf_protect
def login(request):
    form = Credentials(data=request.data)
    form.is_valid(raise_exception=True)
    user = auth.authenticate(request, **form.validated_data)
    if user is None:
        return Response({"detail": "Invalid email or password."}, status=401)
    auth.login(request, user)
    return Response(profile(user))


@never_cache
@api_view(["GET"])
def me(request):
    return Response(profile(request.user))


@api_view(["POST"])
def logout(request):
    auth.logout(request)
    return Response(status=204)
