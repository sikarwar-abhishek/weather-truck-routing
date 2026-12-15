from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers


class RouteAnalysisRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departure_time = serializers.DateTimeField()
    load_weight_lb = serializers.FloatField()
    checkpoint_interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_load_weight_lb(self, value):
        if value <= 0:
            raise serializers.ValidationError("Load weight must be positive.")
        return value

    def validate_departure_time(self, value):
        now = timezone.now()
        if value < now - timedelta(hours=1):
            raise serializers.ValidationError("Departure cannot be in the past.")
        if value > now + timedelta(days=settings.FORECAST_WINDOW_DAYS):
            raise serializers.ValidationError(
                f"Departure must be within {settings.FORECAST_WINDOW_DAYS} days (forecast window)."
            )
        return value

    def validate(self, attrs):
        if attrs["origin"].strip().lower() == attrs["destination"].strip().lower():
            raise serializers.ValidationError("Origin and destination must differ.")
        return attrs
