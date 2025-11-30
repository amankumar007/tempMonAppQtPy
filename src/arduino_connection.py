"""Module for handling Arduino serial connection."""
import serial
import serial.tools.list_ports
import time
import platform
import os
from typing import Optional, List, Tuple


class ArduinoConnection:
    """Handles serial connection to Arduino device."""
    
    def __init__(self, port: str, baud: int = 115200, timeout: float = 0.1):
        """
        Initialize Arduino connection.
        
        Args:
            port: Serial port path (e.g., "/dev/cu.usbserial-110" or "COM3")
            baud: Baud rate (default: 115200)
            timeout: Serial timeout in seconds (default: 0.1)
        """
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser: Optional[serial.Serial] = None
        self.connected = False
    
    @staticmethod
    def get_arduino_compatible_ports() -> List[str]:
        """
        Get list of Arduino-compatible serial ports based on platform.
        
        Returns:
            List of port device names
        """
        try:
            os_name = platform.system()
            all_ports = serial.tools.list_ports.comports()
            
            if os_name == 'Linux':
                # Linux: ttyUSB* and ttyACM* are common for USB serial devices
                arduino_ports = [p.device for p in all_ports 
                               if '/dev/ttyUSB' in p.device or '/dev/ttyACM' in p.device]
            elif os_name == 'Windows':
                # Windows: COM ports
                arduino_ports = [p.device for p in all_ports if 'COM' in p.device]
            elif os_name == 'Darwin':  # macOS
                # macOS: cu.* is preferred for serial communication, tty.* for terminal
                # Prioritize cu.* devices
                cu_ports = [p.device for p in all_ports if '/dev/cu.' in p.device]
                tty_ports = [p.device for p in all_ports if '/dev/tty.' in p.device]
                arduino_ports = cu_ports + tty_ports  # cu.* first, then tty.*
            else:
                # Other platforms: try all ports
                arduino_ports = [p.device for p in all_ports]
            
            return arduino_ports
        except Exception as e:
            print(f"[0] Error getting Arduino-compatible ports: {e}")
            return []
    
    @staticmethod
    def test_port_connection(port: str, baud: int = 115200, timeout: float = 0.1) -> bool:
        """
        Test if a port can be opened and connected to.
        
        Args:
            port: Port name to test
            baud: Baud rate to use for testing
            timeout: Timeout for testing
            
        Returns:
            True if port can be opened, False otherwise
        """
        test_ser = None
        try:
            test_ser = serial.Serial(port, baud, timeout=timeout)
            test_ser.close()
            return True
        except (serial.SerialException, OSError, IOError):
            return False
        except Exception:
            return False
        finally:
            if test_ser and test_ser.is_open:
                try:
                    test_ser.close()
                except Exception:
                    pass
    
    @staticmethod
    def get_all_connectable_ports(baud: int = 115200, timeout: float = 0.1) -> List[Tuple[str, str]]:
        """
        Get list of ALL ports that can actually be connected to.
        Tests each port by attempting to open it.
        
        Args:
            baud: Baud rate to use for testing
            timeout: Timeout for testing
            
        Returns:
            List of tuples (port_name, description) for each connectable port
        """
        connectable_ports = []
        arduino_ports = ArduinoConnection.get_arduino_compatible_ports()
        
        for port in arduino_ports:
            if ArduinoConnection.test_port_connection(port, baud, timeout):
                # Get description for this port
                try:
                    all_ports = serial.tools.list_ports.comports()
                    for p in all_ports:
                        if p.device == port:
                            description = f"{p.description} ({p.device})"
                            if p.manufacturer:
                                description += f" - {p.manufacturer}"
                            connectable_ports.append((port, description))
                            break
                except Exception:
                    # If we can't get description, just use port name
                    connectable_ports.append((port, port))
        
        return connectable_ports
    
    @staticmethod
    def auto_detect_port() -> Optional[str]:
        """
        Auto-detect the first available Arduino-compatible serial port that can be connected.
        
        Returns:
            Port name string or None if no port found
        """
        connectable_ports = ArduinoConnection.get_all_connectable_ports()
        return connectable_ports[0][0] if connectable_ports else None
    
    def connect(self) -> bool:
        """Establish connection to Arduino with auto-detection."""
        try:
            # Auto-detect port if not specified or if specified port doesn't work
            detected_port = None
            
            if self.port:
                # Try the specified port first
                try:
                    self.ser = serial.Serial(self.port, self.baud, timeout=self.timeout)
                    self.ser.reset_input_buffer()
                    self.connected = True
                    return True
                except Exception:
                    # If specified port fails, try auto-detection
                    detected_port = ArduinoConnection.auto_detect_port()
            else:
                # Auto-detect port
                detected_port = ArduinoConnection.auto_detect_port()
            
            if not detected_port:
                raise Exception("No serial ports found. Please connect an Arduino device.")
            
            # Update port to detected port
            self.port = detected_port
            print(f"Auto-detected and connecting to port: {self.port}")
            
            # Connect to detected port
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baud,
                timeout=self.timeout,
                write_timeout=1,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            self.ser.reset_input_buffer()
            self.connected = True
            return True
        except Exception as e:
            error_msg = f"Failed to connect: {e}"
            print(error_msg)
            self.connected = False
            return False
    
    def disconnect(self):
        """Close serial connection."""
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.connected = False
    
    def read_line(self) -> Optional[str]:
        """
        Read a line from serial port.
        Uses readline() which will wait for newline or timeout.
        
        Returns:
            Decoded line string or None if no data available
        """
        if not self.connected or not self.ser:
            return None
        
        try:
            # Always try to read - readline() will wait for newline or timeout
            # This is more reliable than checking in_waiting first
            raw = self.ser.readline()
            if raw:
                line = raw.decode("utf-8", errors="replace").strip()
                return line if line else None
        except (OSError, IOError, serial.SerialException) as e:
            # Connection lost
            print(f"Connection error reading serial: {e}")
            self.connected = False
            return None
        except Exception as e:
            print(f"Error reading serial: {e}")
            return None
        
        return None
    
    def has_data(self) -> bool:
        """Check if data is available in serial buffer."""
        if not self.connected or not self.ser:
            return False
        try:
            return self.ser.in_waiting > 0
        except (OSError, IOError, AttributeError):
            # Connection lost or invalid - mark as disconnected
            self.connected = False
            return False
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

    @staticmethod
    def list_available_ports() -> List[Tuple[str, str]]:
        """
        List all available serial ports (without testing connection).
        
        Returns:
            List of tuples (port_name, description) for each available port
        """
        ports = serial.tools.list_ports.comports()
        port_list = []
        for port in ports:
            # Format: (port.device, description)
            description = f"{port.description} ({port.device})"
            if port.manufacturer:
                description += f" - {port.manufacturer}"
            port_list.append((port.device, description))
        return port_list
    
    @staticmethod
    def list_connectable_ports(baud: int = 115200) -> List[Tuple[str, str]]:
        """
        List all serial ports that can actually be connected to.
        This tests each port by attempting to open it.
        
        Args:
            baud: Baud rate to use for testing connections
            
        Returns:
            List of tuples (port_name, description) for each connectable port
        """
        return ArduinoConnection.get_all_connectable_ports(baud=baud)

