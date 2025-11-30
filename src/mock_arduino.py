"""Mock Arduino connection for testing without physical device."""
import time
import random
import math
from typing import Optional
from datetime import datetime


class MockArduinoConnection:
    """Simulates Arduino serial connection for testing."""
    
    def __init__(self, port: str = None, baud: int = 115200, timeout: float = 0.1):
        """
        Initialize mock Arduino connection.
        
        Args:
            port: Not used in mock mode, kept for compatibility
            baud: Not used in mock mode, kept for compatibility
            timeout: Not used in mock mode, kept for compatibility
        """
        self.port = port or "MOCK_DEVICE"
        self.baud = baud
        self.timeout = timeout
        self.connected = False
        self.start_time = None
        self.base_ambient = 25.0  # Base ambient temperature
        self.base_sensor1 = 30.0  # Base sensor 1 temperature
        self.base_sensor2 = 32.0  # Base sensor 2 temperature
        self.base_sensor3 = 28.0  # Base sensor 3 temperature
        self.base_sensor4 = 35.0  # Base sensor 4 temperature
        self.header_sent = False
        self.data_count = 0
        self.last_read_time = None
    
    def connect(self) -> bool:
        """Establish mock connection."""
        self.connected = True
        self.start_time = time.time()
        self.header_sent = False
        self.data_count = 0
        self.last_read_time = None
        print("Mock Arduino: Connected and ready to send data")
        return True
    
    def disconnect(self):
        """Close mock connection."""
        self.connected = False
        self.header_sent = False
        self.data_count = 0
    
    def read_line(self) -> Optional[str]:
        """
        Generate a mock data line simulating Arduino output.
        
        Returns:
            Simulated data line string or None
        """
        if not self.connected:
            return None
        
        # Send header first (matching Arduino code format)
        if not self.header_sent:
            self.header_sent = True
            print("Mock Arduino: Sending header")
            return "Ambient_Temperature(°C),Temperature_sensor-1(°C),Temperature_sensor-2(°C),Temperature_sensor-3(°C),Temperature_sensor-4(°C)"
        
        # Control data rate - match Arduino's 1Hz (1 second delay)
        current_time = time.time()
        if self.last_read_time is not None:
            time_since_last = current_time - self.last_read_time
            if time_since_last < 1.0:  # Match Arduino's 1Hz rate
                return None  # Return None to indicate no new data yet
        
        self.last_read_time = current_time
        self.data_count += 1
        
        # Generate realistic temperature data with some variation
        elapsed = time.time() - self.start_time
        
        # Simulate temperature variations (sine wave + noise) for each sensor
        ambient_variation = 2.0 * math.sin(elapsed / 10.0)  # Slow variation
        sensor1_variation = 3.0 * math.sin(elapsed / 8.0)   # Different pattern
        sensor2_variation = 2.5 * math.sin(elapsed / 7.0)  # Different pattern
        sensor3_variation = 3.5 * math.sin(elapsed / 9.0)   # Different pattern
        sensor4_variation = 4.0 * math.sin(elapsed / 6.0)   # Different pattern
        
        # Add noise to each reading
        noise_ambient = random.uniform(-0.5, 0.5)
        noise_s1 = random.uniform(-0.5, 0.5)
        noise_s2 = random.uniform(-0.5, 0.5)
        noise_s3 = random.uniform(-0.5, 0.5)
        noise_s4 = random.uniform(-0.5, 0.5)
        
        ambient = self.base_ambient + ambient_variation + noise_ambient
        sensor1 = self.base_sensor1 + sensor1_variation + noise_s1
        sensor2 = self.base_sensor2 + sensor2_variation + noise_s2
        sensor3 = self.base_sensor3 + sensor3_variation + noise_s3
        sensor4 = self.base_sensor4 + sensor4_variation + noise_s4
        
        # Format like Arduino output: "ambient, sensor1, sensor2, sensor3, sensor4"
        data_line = f"{ambient:.2f}, {sensor1:.2f}, {sensor2:.2f}, {sensor3:.2f}, {sensor4:.2f}"
        if self.data_count % 10 == 0:  # Print every 10th reading
            print(f"Mock Arduino: Generated data #{self.data_count}: {data_line}")
        return data_line
    
    def has_data(self) -> bool:
        """Check if data is available (always True in mock mode when connected)."""
        if not self.connected:
            return False
        
        # For mock mode, check if enough time has passed since last read
        current_time = time.time()
        if self.last_read_time is None:
            return True  # First read after header, always ready
        
        time_since_last = current_time - self.last_read_time
        return time_since_last >= 1.0  # Ready for next reading (1Hz rate matching Arduino)
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

