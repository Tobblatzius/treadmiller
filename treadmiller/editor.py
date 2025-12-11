"""
Editor for applying segments to TCX trackpoints.
"""
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass

from .parsers.tcx_parser import Trackpoint
from .calculator import Calculator


@dataclass
class Segment:
    """Represents a segment with specific pace and incline."""
    start_time: datetime
    end_time: datetime
    pace_min_per_km: Optional[float] = None  # If set, use this pace
    speed_mph: Optional[float] = None  # Alternative: speed in mph
    speed_kmh: Optional[float] = None  # Alternative: speed in km/h
    incline_percent: float = 0.0  # Incline as percentage
    distance_meters: Optional[float] = None  # If set, override calculated distance

    def is_configured(self) -> bool:
        """Check if the segment has speed/pace configured."""
        return (self.pace_min_per_km is not None or
                self.speed_mph is not None or
                self.speed_kmh is not None)

    def get_speed_ms(self) -> float:
        """Get speed in m/s from whichever unit was specified."""
        if self.pace_min_per_km is not None:
            return Calculator.pace_to_speed_ms(self.pace_min_per_km)
        elif self.speed_mph is not None:
            return Calculator.mph_to_speed_ms(self.speed_mph)
        elif self.speed_kmh is not None:
            return Calculator.kmh_to_speed_ms(self.speed_kmh)
        else:
            raise ValueError("No speed/pace specified for segment")

    def __post_init__(self):
        """Validate segment."""
        if self.start_time >= self.end_time:
            raise ValueError("Start time must be before end time")

        # Ensure at most one speed/pace is set (can be zero for unconfigured segments)
        speed_count = sum([
            self.pace_min_per_km is not None,
            self.speed_mph is not None,
            self.speed_kmh is not None
        ])
        if speed_count > 1:
            raise ValueError("Can only specify one of: pace_min_per_km, speed_mph, speed_kmh")


class SegmentEditor:
    """Applies segments to trackpoints, recalculating distance and altitude."""

    def __init__(self, trackpoints: List[Trackpoint]):
        """Initialize editor with trackpoints."""
        self.original_trackpoints = trackpoints
        self.edited_trackpoints: Optional[List[Trackpoint]] = None

    def apply_segments(self, segments: List[Segment]) -> List[Trackpoint]:
        """
        Apply segments to trackpoints, updating speed, distance, and altitude.

        Args:
            segments: List of segments to apply

        Returns:
            Updated list of trackpoints with new speed, distance, and altitude
        """
        # Create copies of trackpoints to avoid modifying originals
        edited = []
        for tp in self.original_trackpoints:
            edited.append(Trackpoint(
                time=tp.time,
                heart_rate=tp.heart_rate,  # Preserve heart rate
                distance_meters=tp.distance_meters,
                speed_ms=tp.speed_ms,
                altitude_meters=tp.altitude_meters,
                cadence=tp.cadence  # Preserve cadence
            ))

        # Sort segments by start time
        sorted_segments = sorted(segments, key=lambda s: s.start_time)

        # Apply each segment
        cumulative_distance = 0.0
        cumulative_altitude = 0.0

        for i, tp in enumerate(edited):
            # Find which segment this trackpoint belongs to
            segment = self._find_segment(tp.time, sorted_segments)

            if segment:
                # Calculate time since last trackpoint
                if i == 0:
                    time_delta_seconds = 0.0
                else:
                    time_delta = (tp.time - edited[i - 1].time).total_seconds()
                    time_delta_seconds = max(0.0, time_delta)

                # Set speed from segment
                speed_ms = segment.get_speed_ms()
                tp.speed_ms = speed_ms

                # Calculate distance for this interval
                if segment.distance_meters is not None and i == 0:
                    # If segment specifies total distance, we'll distribute it
                    # This is a simplified approach - could be improved
                    segment_duration = (segment.end_time - segment.start_time).total_seconds()
                    if segment_duration > 0:
                        distance_delta = (time_delta_seconds / segment_duration) * segment.distance_meters
                    else:
                        distance_delta = 0.0
                else:
                    # Calculate distance from speed and time
                    distance_delta = Calculator.calculate_distance_meters(speed_ms, time_delta_seconds)

                cumulative_distance += distance_delta
                tp.distance_meters = cumulative_distance

                # Calculate altitude change from incline
                altitude_delta = Calculator.incline_to_altitude_gain(
                    segment.incline_percent,
                    distance_delta
                )
                cumulative_altitude += altitude_delta
                tp.altitude_meters = cumulative_altitude

            else:
                # No segment defined for this trackpoint - keep original values or set defaults
                if i > 0:
                    # Maintain previous values
                    time_delta = (tp.time - edited[i - 1].time).total_seconds()
                    if tp.speed_ms is not None:
                        distance_delta = Calculator.calculate_distance_meters(tp.speed_ms, time_delta)
                        cumulative_distance += distance_delta
                    tp.distance_meters = cumulative_distance
                    tp.altitude_meters = cumulative_altitude
                else:
                    tp.distance_meters = 0.0
                    tp.altitude_meters = 0.0

        self.edited_trackpoints = edited
        return edited

    def _find_segment(self, time: datetime, segments: List[Segment]) -> Optional[Segment]:
        """Find the segment that contains the given time."""
        for segment in segments:
            if segment.start_time <= time <= segment.end_time:
                return segment
        return None

    def get_total_distance_km(self) -> float:
        """Get total distance in kilometers."""
        if not self.edited_trackpoints:
            raise ValueError("No edited trackpoints available")

        if not self.edited_trackpoints:
            return 0.0

        last_tp = self.edited_trackpoints[-1]
        if last_tp.distance_meters is None:
            return 0.0

        return last_tp.distance_meters / 1000

    def get_total_elevation_gain(self) -> float:
        """Get total elevation gain in meters."""
        if not self.edited_trackpoints:
            raise ValueError("No edited trackpoints available")

        total_gain = 0.0
        for i in range(1, len(self.edited_trackpoints)):
            prev_alt = self.edited_trackpoints[i - 1].altitude_meters or 0.0
            curr_alt = self.edited_trackpoints[i].altitude_meters or 0.0
            gain = curr_alt - prev_alt
            if gain > 0:
                total_gain += gain

        return total_gain

    def get_summary(self) -> dict:
        """Get summary statistics of the edited activity."""
        if not self.edited_trackpoints:
            raise ValueError("No edited trackpoints available")

        total_distance_km = self.get_total_distance_km()
        total_elevation_gain = self.get_total_elevation_gain()

        # Calculate duration
        start_time = self.edited_trackpoints[0].time
        end_time = self.edited_trackpoints[-1].time
        duration_seconds = (end_time - start_time).total_seconds()
        duration_minutes = duration_seconds / 60

        # Average pace
        if total_distance_km > 0:
            avg_pace_min_per_km = duration_minutes / total_distance_km
        else:
            avg_pace_min_per_km = 0.0

        return {
            'total_distance_km': total_distance_km,
            'total_elevation_gain_m': total_elevation_gain,
            'duration_minutes': duration_minutes,
            'avg_pace_min_per_km': avg_pace_min_per_km,
            'start_time': start_time,
            'end_time': end_time,
            'num_trackpoints': len(self.edited_trackpoints)
        }
