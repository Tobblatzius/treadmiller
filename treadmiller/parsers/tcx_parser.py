"""
TCX file parser for reading and writing Garmin Training Center XML files.
"""
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Trackpoint:
    """Represents a single trackpoint in a TCX file."""
    time: datetime
    heart_rate: Optional[int] = None
    distance_meters: Optional[float] = None
    speed_ms: Optional[float] = None  # meters per second
    altitude_meters: Optional[float] = None
    cadence: Optional[int] = None  # steps per minute

    def to_dict(self) -> Dict:
        """Convert trackpoint to dictionary."""
        return {
            'time': self.time.isoformat(),
            'heart_rate': self.heart_rate,
            'distance_meters': self.distance_meters,
            'speed_ms': self.speed_ms,
            'altitude_meters': self.altitude_meters,
            'cadence': self.cadence
        }


class TCXParser:
    """Parser for TCX files."""

    # XML namespaces used in TCX files
    NAMESPACES = {
        'tcx': 'http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2',
        'ext': 'http://www.garmin.com/xmlschemas/ActivityExtension/v2',
        'ns3': 'http://www.garmin.com/xmlschemas/ActivityExtension/v2'
    }

    def __init__(self, filepath: Optional[str] = None):
        """Initialize parser with optional filepath."""
        self.filepath = filepath
        self.tree: Optional[ET.ElementTree] = None
        self.root: Optional[ET.Element] = None
        self.trackpoints: List[Trackpoint] = []

        if filepath:
            self.parse(filepath)

    def parse(self, filepath: str) -> List[Trackpoint]:
        """Parse TCX file and extract trackpoints."""
        self.filepath = filepath
        self.tree = ET.parse(filepath)
        self.root = self.tree.getroot()

        # Register namespaces for writing (skip default namespace)
        ET.register_namespace('', 'http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2')
        ET.register_namespace('ext', 'http://www.garmin.com/xmlschemas/ActivityExtension/v2')

        self.trackpoints = []

        # Find all trackpoints
        for trackpoint in self.root.findall('.//tcx:Trackpoint', self.NAMESPACES):
            tp = self._parse_trackpoint(trackpoint)
            if tp:
                self.trackpoints.append(tp)

        return self.trackpoints

    def _parse_trackpoint(self, elem: ET.Element) -> Optional[Trackpoint]:
        """Parse a single trackpoint element."""
        # Time is required
        time_elem = elem.find('tcx:Time', self.NAMESPACES)
        if time_elem is None or time_elem.text is None:
            return None

        time = datetime.fromisoformat(time_elem.text.replace('Z', '+00:00'))

        # Optional fields
        hr_elem = elem.find('.//tcx:HeartRateBpm/tcx:Value', self.NAMESPACES)
        heart_rate = int(hr_elem.text) if hr_elem is not None and hr_elem.text else None

        dist_elem = elem.find('tcx:DistanceMeters', self.NAMESPACES)
        distance = float(dist_elem.text) if dist_elem is not None and dist_elem.text else None

        alt_elem = elem.find('tcx:AltitudeMeters', self.NAMESPACES)
        altitude = float(alt_elem.text) if alt_elem is not None and alt_elem.text else None

        # Speed might be in extensions
        speed = None
        speed_elem = elem.find('.//ext:Speed', self.NAMESPACES)
        if speed_elem is None:
            speed_elem = elem.find('.//ns3:Speed', self.NAMESPACES)
        if speed_elem is not None and speed_elem.text:
            speed = float(speed_elem.text)

        # Cadence might be in main element or extensions
        cadence = None
        cadence_elem = elem.find('tcx:Cadence', self.NAMESPACES)
        if cadence_elem is None:
            cadence_elem = elem.find('.//ext:RunCadence', self.NAMESPACES)
        if cadence_elem is None:
            cadence_elem = elem.find('.//ns3:RunCadence', self.NAMESPACES)
        if cadence_elem is not None and cadence_elem.text:
            cadence = int(cadence_elem.text)

        return Trackpoint(
            time=time,
            heart_rate=heart_rate,
            distance_meters=distance,
            speed_ms=speed,
            altitude_meters=altitude,
            cadence=cadence
        )

    def update_trackpoints(self, trackpoints: List[Trackpoint]) -> None:
        """Update the TCX tree with modified trackpoints."""
        if self.root is None:
            raise ValueError("No TCX file loaded")

        # Find all trackpoint elements
        tp_elements = self.root.findall('.//tcx:Trackpoint', self.NAMESPACES)

        if len(tp_elements) != len(trackpoints):
            raise ValueError(f"Trackpoint count mismatch: {len(tp_elements)} in file vs {len(trackpoints)} provided")

        # Update each trackpoint
        for elem, tp in zip(tp_elements, trackpoints):
            self._update_trackpoint_element(elem, tp)

        self.trackpoints = trackpoints

    def _update_trackpoint_element(self, elem: ET.Element, tp: Trackpoint) -> None:
        """Update a single trackpoint element with new data."""
        # Update distance
        dist_elem = elem.find('tcx:DistanceMeters', self.NAMESPACES)
        if dist_elem is not None and tp.distance_meters is not None:
            dist_elem.text = f"{tp.distance_meters:.2f}"
        elif tp.distance_meters is not None:
            dist_elem = ET.SubElement(elem, '{http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2}DistanceMeters')
            dist_elem.text = f"{tp.distance_meters:.2f}"

        # Update altitude (used for incline simulation)
        alt_elem = elem.find('tcx:AltitudeMeters', self.NAMESPACES)
        if alt_elem is not None and tp.altitude_meters is not None:
            alt_elem.text = f"{tp.altitude_meters:.2f}"
        elif tp.altitude_meters is not None:
            alt_elem = ET.SubElement(elem, '{http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2}AltitudeMeters')
            alt_elem.text = f"{tp.altitude_meters:.2f}"

        # Update speed in extensions
        if tp.speed_ms is not None:
            # Find or create Extensions element
            extensions = elem.find('tcx:Extensions', self.NAMESPACES)
            if extensions is None:
                extensions = ET.SubElement(elem, '{http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2}Extensions')

            # Find or create TPX element
            tpx = extensions.find('ext:TPX', self.NAMESPACES)
            if tpx is None:
                tpx = extensions.find('ns3:TPX', self.NAMESPACES)
            if tpx is None:
                tpx = ET.SubElement(extensions, '{http://www.garmin.com/xmlschemas/ActivityExtension/v2}TPX')

            # Update or create Speed element
            speed_elem = tpx.find('ext:Speed', self.NAMESPACES)
            if speed_elem is None:
                speed_elem = tpx.find('ns3:Speed', self.NAMESPACES)
            if speed_elem is not None:
                speed_elem.text = f"{tp.speed_ms:.6f}"
            else:
                speed_elem = ET.SubElement(tpx, '{http://www.garmin.com/xmlschemas/ActivityExtension/v2}Speed')
                speed_elem.text = f"{tp.speed_ms:.6f}"

    def write(self, output_path: str) -> None:
        """Write the modified TCX tree to a file."""
        if self.tree is None:
            raise ValueError("No TCX file loaded")

        # Pretty print with indentation
        self._indent(self.root)
        self.tree.write(output_path, encoding='utf-8', xml_declaration=True)

    def _indent(self, elem: ET.Element, level: int = 0) -> None:
        """Add indentation to XML for pretty printing."""
        indent = "\n" + "  " * level
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = indent + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = indent
            for child in elem:
                self._indent(child, level + 1)
            if not child.tail or not child.tail.strip():
                child.tail = indent
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = indent

    def get_time_range(self) -> tuple[datetime, datetime]:
        """Get the start and end times of the activity."""
        if not self.trackpoints:
            raise ValueError("No trackpoints loaded")
        return self.trackpoints[0].time, self.trackpoints[-1].time
