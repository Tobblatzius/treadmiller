"""
Calculators for pace, speed, distance, and incline.
"""
from typing import Optional


class Calculator:
    """Utility class for fitness calculations."""

    @staticmethod
    def pace_to_speed_ms(pace_min_per_km: float) -> float:
        """
        Convert pace (min/km) to speed (m/s).

        Args:
            pace_min_per_km: Pace in minutes per kilometer

        Returns:
            Speed in meters per second
        """
        if pace_min_per_km <= 0:
            raise ValueError("Pace must be positive")

        # Convert min/km to m/s
        # 1 km = 1000m, pace is in minutes, so convert to seconds
        km_per_min = 1 / pace_min_per_km
        m_per_sec = (km_per_min * 1000) / 60
        return m_per_sec

    @staticmethod
    def mph_to_speed_ms(mph: float) -> float:
        """
        Convert speed from mph to m/s.

        Args:
            mph: Speed in miles per hour

        Returns:
            Speed in meters per second
        """
        if mph <= 0:
            raise ValueError("Speed must be positive")

        # 1 mile = 1609.34 meters, 1 hour = 3600 seconds
        return mph * 1609.34 / 3600

    @staticmethod
    def kmh_to_speed_ms(kmh: float) -> float:
        """
        Convert speed from km/h to m/s.

        Args:
            kmh: Speed in kilometers per hour

        Returns:
            Speed in meters per second
        """
        if kmh <= 0:
            raise ValueError("Speed must be positive")

        # 1 km = 1000m, 1 hour = 3600 seconds
        return kmh * 1000 / 3600

    @staticmethod
    def speed_ms_to_pace_min_per_km(speed_ms: float) -> float:
        """
        Convert speed (m/s) to pace (min/km).

        Args:
            speed_ms: Speed in meters per second

        Returns:
            Pace in minutes per kilometer
        """
        if speed_ms <= 0:
            raise ValueError("Speed must be positive")

        # m/s to km/min, then invert for min/km
        km_per_sec = speed_ms / 1000
        km_per_min = km_per_sec * 60
        min_per_km = 1 / km_per_min
        return min_per_km

    @staticmethod
    def speed_ms_to_mph(speed_ms: float) -> float:
        """
        Convert speed from m/s to mph.

        Args:
            speed_ms: Speed in meters per second

        Returns:
            Speed in miles per hour
        """
        if speed_ms <= 0:
            raise ValueError("Speed must be positive")

        return speed_ms * 3600 / 1609.34

    @staticmethod
    def speed_ms_to_kmh(speed_ms: float) -> float:
        """
        Convert speed from m/s to km/h.

        Args:
            speed_ms: Speed in meters per second

        Returns:
            Speed in kilometers per hour
        """
        if speed_ms <= 0:
            raise ValueError("Speed must be positive")

        return speed_ms * 3600 / 1000

    @staticmethod
    def calculate_distance_meters(speed_ms: float, duration_seconds: float) -> float:
        """
        Calculate distance from speed and duration.

        Args:
            speed_ms: Speed in meters per second
            duration_seconds: Duration in seconds

        Returns:
            Distance in meters
        """
        return speed_ms * duration_seconds

    @staticmethod
    def incline_to_altitude_gain(incline_percent: float, distance_meters: float) -> float:
        """
        Calculate altitude gain from incline percentage and distance.

        Args:
            incline_percent: Incline as a percentage (e.g., 5.0 for 5%)
            distance_meters: Distance traveled

        Returns:
            Altitude gain in meters
        """
        return (incline_percent / 100) * distance_meters

    @staticmethod
    def format_pace(pace_min_per_km: float) -> str:
        """
        Format pace as MM:SS per km.

        Args:
            pace_min_per_km: Pace in minutes per kilometer

        Returns:
            Formatted string like "5:30"
        """
        minutes = int(pace_min_per_km)
        seconds = int((pace_min_per_km - minutes) * 60)
        return f"{minutes}:{seconds:02d}"

    @staticmethod
    def parse_pace(pace_str: str) -> float:
        """
        Parse pace from MM:SS format to decimal minutes.

        Args:
            pace_str: Pace string like "5:30"

        Returns:
            Pace in minutes per kilometer
        """
        parts = pace_str.split(':')
        if len(parts) != 2:
            raise ValueError("Pace must be in MM:SS format")

        minutes = int(parts[0])
        seconds = int(parts[1])

        return minutes + (seconds / 60)
