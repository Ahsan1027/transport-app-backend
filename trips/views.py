from datetime import datetime
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .serializers import TripInputSerializer, TripSerializer
from .models import Trip
from .services import (
    geocode,
    get_route_legs,
    build_timeline,
    timeline_to_daily_logs,
    recap_70hr_8day,
)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def plan_trip(request):
    ser = TripInputSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)
    data = ser.validated_data

    current = geocode(data["current_location"])
    pickup = geocode(data["pickup_location"])
    dropoff = geocode(data["dropoff_location"])
    if not current or not pickup or not dropoff:
        return Response(
            {"error": "Could not geocode one or more locations. Use clear addresses."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    leg1, leg2 = get_route_legs(current, pickup, dropoff)
    if not leg1 or not leg2:
        return Response(
            {"error": "Could not compute route."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    drive_to_pickup = leg1["duration_hrs"]
    drive_to_dropoff = leg2["duration_hrs"]
    start_dt = datetime.utcnow()
    timeline = build_timeline(
        start_dt,
        drive_to_pickup,
        drive_to_dropoff,
        data["current_cycle_used_hrs"],
    )
    daily_logs = timeline_to_daily_logs(timeline)
    daily_logs = recap_70hr_8day(daily_logs, data["current_cycle_used_hrs"])

    trip = Trip.objects.create(
        user=request.user,
        current_location=data["current_location"],
        pickup_location=data["pickup_location"],
        dropoff_location=data["dropoff_location"],
        current_cycle_used_hrs=data["current_cycle_used_hrs"],
        carrier_name=data.get("carrier_name", ""),
        main_office_address=data.get("main_office_address", ""),
        home_terminal_address=data.get("home_terminal_address", ""),
        vehicle_info=data.get("vehicle_info", ""),
    )

    stops_for_map = []
    for ev in timeline:
        start = ev["start"]
        stops_for_map.append(
            {
                "time": start,
                "status": ev["status"],
                "label": ev.get("label", ev["status"]),
            }
        )

    return Response(
        {
            "trip_id": trip.id,
            "carrier_name": trip.carrier_name,
            "main_office_address": trip.main_office_address,
            "home_terminal_address": trip.home_terminal_address,
            "vehicle_info": trip.vehicle_info,
            "route": {
                "leg1": {
                    "geometry": leg1["geometry"],
                    "distance_miles": leg1["distance_miles"],
                    "duration_hrs": leg1["duration_hrs"],
                },
                "leg2": {
                    "geometry": leg2["geometry"],
                    "distance_miles": leg2["distance_miles"],
                    "duration_hrs": leg2["duration_hrs"],
                },
                "waypoints": [
                    {"lat": current[0], "lon": current[1], "label": "Current"},
                    {"lat": pickup[0], "lon": pickup[1], "label": "Pickup"},
                    {"lat": dropoff[0], "lon": dropoff[1], "label": "Dropoff"},
                ],
            },
            "timeline": timeline,
            "stops": stops_for_map,
            "daily_logs": daily_logs,
            "summary": {
                "total_distance_miles": round(
                    leg1["distance_miles"] + leg2["distance_miles"], 2
                ),
                "drive_to_pickup_hrs": drive_to_pickup,
                "drive_to_dropoff_hrs": drive_to_dropoff,
            },
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_trips(request):
    trips = Trip.objects.filter(user=request.user).order_by("-created_at")[:50]
    return Response(TripSerializer(trips, many=True).data)
