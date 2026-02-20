from rest_framework import serializers
from .models import Trip


class TripInputSerializer(serializers.Serializer):
    current_location = serializers.CharField()
    pickup_location = serializers.CharField()
    dropoff_location = serializers.CharField()
    current_cycle_used_hrs = serializers.FloatField(default=0, min_value=0)
    carrier_name = serializers.CharField(required=False, allow_blank=True, default="")
    main_office_address = serializers.CharField(required=False, allow_blank=True, default="")
    home_terminal_address = serializers.CharField(required=False, allow_blank=True, default="")
    vehicle_info = serializers.CharField(required=False, allow_blank=True, default="")


class TripSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trip
        fields = [
            "id",
            "current_location",
            "pickup_location",
            "dropoff_location",
            "current_cycle_used_hrs",
            "carrier_name",
            "main_office_address",
            "home_terminal_address",
            "vehicle_info",
            "created_at",
        ]
