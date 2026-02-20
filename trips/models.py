from django.conf import settings
from django.db import models


class Trip(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="trips",
    )
    current_location = models.CharField(max_length=500)
    pickup_location = models.CharField(max_length=500)
    dropoff_location = models.CharField(max_length=500)
    current_cycle_used_hrs = models.FloatField(default=0)
    carrier_name = models.CharField(max_length=255, blank=True)
    main_office_address = models.CharField(max_length=500, blank=True)
    home_terminal_address = models.CharField(max_length=500, blank=True)
    vehicle_info = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
