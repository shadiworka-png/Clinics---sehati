from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import current_user

from .models import DeviceToken, token_digest


class DeviceSerializer(serializers.Serializer[Any]):
    platform = serializers.ChoiceField(choices=DeviceToken.Platform.choices)
    token = serializers.CharField(max_length=4096)


class TokenSerializer(serializers.Serializer[Any]):
    token = serializers.CharField(max_length=4096)


class MyDevices(APIView):
    """Register this device for push (POST) or stop push to it, e.g. on logout (DELETE)."""

    @extend_schema(request=DeviceSerializer, responses={201: None})
    def post(self, request: Request) -> Response:
        body = DeviceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        token = body.validated_data["token"]
        # A token belongs to one device: if another account used this phone before, move it.
        DeviceToken.objects.update_or_create(
            token_hash=token_digest(token),
            defaults={
                "user": current_user(request),
                "platform": body.validated_data["platform"],
                "token": token,
            },
        )
        return Response(status=status.HTTP_201_CREATED)

    @extend_schema(request=TokenSerializer, responses={204: None})
    def delete(self, request: Request) -> Response:
        body = TokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        DeviceToken.objects.filter(
            user=current_user(request), token_hash=token_digest(body.validated_data["token"])
        ).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
