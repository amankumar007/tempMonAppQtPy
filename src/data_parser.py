"""Module for parsing temperature data from Arduino."""
from typing import Optional, Tuple


class DataParser:
    """Handles parsing of temperature data from serial lines."""
    
    @staticmethod
    def parse_two_values(line: str) -> Optional[Tuple[float, float]]:
        """
        Parse two temperature values from a comma-separated line.
        (Kept for backward compatibility)
        
        Args:
            line: Input line string (e.g., "25.5, 30.2")
            
        Returns:
            Tuple of (ambient_temp, t1_temp) or None if parsing fails
        """
        if not line or not line.strip():
            return None
        
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            return None
        
        try:
            amb = float(parts[0])
            t1 = float(parts[1])
            return amb, t1
        except ValueError:
            return None
    
    @staticmethod
    def parse_five_values(line: str) -> Optional[Tuple[float, float, float, float, float]]:
        """
        Parse five temperature values from a comma-separated line.
        Format: ambient, sensor1, sensor2, sensor3, sensor4
        
        Args:
            line: Input line string (e.g., "25.5, 30.2, 32.1, 28.5, 35.0")
            
        Returns:
            Tuple of (ambient, sensor1, sensor2, sensor3, sensor4) or None if parsing fails
        """
        if not line or not line.strip():
            return None
        
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 5:
            return None
        
        try:
            ambient = float(parts[0])
            sensor1 = float(parts[1])
            sensor2 = float(parts[2])
            sensor3 = float(parts[3])
            sensor4 = float(parts[4])
            return ambient, sensor1, sensor2, sensor3, sensor4
        except ValueError:
            return None
    
    @staticmethod
    def is_header(line: str) -> bool:
        """
        Check if a line is a header line.
        
        Args:
            line: Input line string
            
        Returns:
            True if line appears to be a header
        """
        return (line.startswith("Ambient_Temperature") or 
                line.startswith("Ambient") or
                "Temperature_sensor" in line)

