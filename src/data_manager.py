"""Module for managing temperature data storage and retrieval."""
import csv
import datetime
from typing import List, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TemperatureReading:
    """Data class for a single temperature reading."""
    timestamp: datetime.datetime
    ambient: float
    sensor1: float
    sensor2: float
    sensor3: float
    sensor4: float
    
    def to_dict(self) -> dict:
        """Convert to dictionary for easy access."""
        return {
            "timestamp": self.timestamp,
            "date": self.timestamp.strftime("%Y-%m-%d"),
            "time": self.timestamp.strftime("%H:%M:%S"),
            "ambient": self.ambient,
            "sensor1": self.sensor1,
            "sensor2": self.sensor2,
            "sensor3": self.sensor3,
            "sensor4": self.sensor4
        }


class DataManager:
    """Manages temperature data storage and retrieval."""
    
    def __init__(self, output_file: Optional[str] = None):
        """
        Initialize data manager.
        
        Args:
            output_file: Optional CSV file path for logging
        """
        self.readings: List[TemperatureReading] = []
        self.output_file = output_file
        self.csv_writer: Optional[csv.writer] = None
        self.csv_file = None
        self.is_recording = False
        
        if output_file:
            self._init_csv()
    
    def start_recording(self):
        """Start recording data to CSV."""
        # Ensure CSV file is open before starting recording
        if not self.csv_file and self.output_file:
            self._init_csv()
        
        self.is_recording = True
        print(f"DataManager: Recording started (is_recording={self.is_recording}, csv_writer={self.csv_writer is not None}, csv_file={self.csv_file is not None}, output_file={self.output_file})")
        
        # Verify file is actually writable
        if self.csv_file:
            try:
                # Test write a comment to verify file is open
                self.csv_file.flush()
                print(f"DataManager: CSV file verified and ready for writing")
            except Exception as e:
                print(f"DataManager: ERROR - CSV file not writable: {e}")
                self.is_recording = False
    
    def stop_recording(self):
        """Stop recording data to CSV."""
        self.is_recording = False
        print(f"DataManager: Recording stopped (is_recording={self.is_recording})")
        # Flush any remaining data
        if self.csv_file:
            try:
                self.csv_file.flush()
                print("DataManager: CSV file flushed")
            except Exception as e:
                print(f"DataManager: Error flushing CSV: {e}")
    
    def _init_csv(self):
        """Initialize CSV file for logging."""
        if self.output_file:
            try:
                # Close existing file if open
                if self.csv_file:
                    try:
                        self.csv_file.close()
                    except Exception:
                        pass
                
                # Open new file (overwrite if exists, but we use timestamp so it shouldn't)
                self.csv_file = open(self.output_file, "w", newline="")
                self.csv_writer = csv.writer(self.csv_file)
                self.csv_writer.writerow(["Date", "Time", "Ambient", "Sensor1", "Sensor2", "Sensor3", "Sensor4"])
                self.csv_file.flush()  # Flush header immediately
                print(f"DataManager: CSV initialized - {self.output_file}")
                print(f"DataManager: csv_file={self.csv_file is not None}, csv_writer={self.csv_writer is not None}")
            except Exception as e:
                print(f"Failed to initialize CSV file: {e}")
    
    def add_reading(self, ambient: float, sensor1: float, sensor2: float, sensor3: float, sensor4: float, timestamp: Optional[datetime.datetime] = None):
        """
        Add a new temperature reading.
        
        Args:
            ambient: Ambient temperature value
            sensor1: Sensor 1 temperature value
            sensor2: Sensor 2 temperature value
            sensor3: Sensor 3 temperature value
            sensor4: Sensor 4 temperature value
            timestamp: Optional timestamp (defaults to now)
        """
        if timestamp is None:
            timestamp = datetime.datetime.now()
        
        reading = TemperatureReading(
            timestamp=timestamp, 
            ambient=ambient, 
            sensor1=sensor1, 
            sensor2=sensor2, 
            sensor3=sensor3, 
            sensor4=sensor4
        )
        self.readings.append(reading)
        
        # Write to CSV only if recording is enabled
        if self.is_recording:
            # Ensure CSV is open before writing
            if not self.csv_file and self.output_file:
                self._init_csv()
            
            if self.csv_writer and self.csv_file:
                try:
                    date_str = timestamp.strftime("%Y-%m-%d")
                    time_str = timestamp.strftime("%H:%M:%S")
                    self.csv_writer.writerow([date_str, time_str, ambient, sensor1, sensor2, sensor3, sensor4])
                    self.csv_file.flush()
                    # Print first few writes and then every 10th to debug
                    if len(self.readings) <= 3 or len(self.readings) % 10 == 0:
                        print(f"CSV: Written row #{len(self.readings)} - {date_str} {time_str} | file={self.output_file}, is_recording={self.is_recording}")
                except Exception as e:
                    print(f"ERROR writing to CSV: {e} | file={self.output_file}, csv_file={self.csv_file is not None}, csv_writer={self.csv_writer is not None}")
            else:
                print(f"⚠️ CSV: Recording but missing writer/file! is_recording={self.is_recording}, writer={self.csv_writer is not None}, file={self.csv_file is not None}, output_file={self.output_file}")
        # Don't print when not recording to avoid spam
    
    def get_recent_readings(self, count: Optional[int] = None) -> List[TemperatureReading]:
        """
        Get recent temperature readings.
        
        Args:
            count: Number of recent readings to return (None for all)
            
        Returns:
            List of TemperatureReading objects
        """
        if count is None:
            return self.readings.copy()
        return self.readings[-count:] if count > 0 else []
    
    def get_timeseries_data(self) -> Tuple[List[datetime.datetime], List[float], List[float], List[float], List[float], List[float]]:
        """
        Get data formatted for plotting.
        
        Returns:
            Tuple of (timestamps, ambient_values, sensor1_values, sensor2_values, sensor3_values, sensor4_values)
        """
        timestamps = [r.timestamp for r in self.readings]
        ambient_vals = [r.ambient for r in self.readings]
        sensor1_vals = [r.sensor1 for r in self.readings]
        sensor2_vals = [r.sensor2 for r in self.readings]
        sensor3_vals = [r.sensor3 for r in self.readings]
        sensor4_vals = [r.sensor4 for r in self.readings]
        return timestamps, ambient_vals, sensor1_vals, sensor2_vals, sensor3_vals, sensor4_vals
    
    def get_latest(self) -> Optional[TemperatureReading]:
        """Get the most recent reading."""
        return self.readings[-1] if self.readings else None
    
    def clear(self):
        """Clear all stored readings."""
        self.readings.clear()
    
    def close(self):
        """Close CSV file if open."""
        if self.csv_file:
            try:
                # Final flush before closing
                if self.is_recording:
                    self.csv_file.flush()
                    print(f"DataManager: Final flush before closing CSV file")
                self.csv_file.close()
                print(f"DataManager: CSV file closed: {self.output_file}")
            except Exception as e:
                print(f"DataManager: Error closing CSV file: {e}")
            finally:
                self.csv_file = None
                self.csv_writer = None
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

