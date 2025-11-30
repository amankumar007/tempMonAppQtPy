"""Main window for Temperature Monitor Application using QtPy."""
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
import serial

from qtpy.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QSpinBox, QCheckBox, QTextEdit, QFileDialog, QMessageBox,
    QGroupBox, QTabWidget, QStatusBar, QComboBox
)
from qtpy.QtCore import Qt, QTimer, Signal, QObject
from qtpy.QtGui import QFont
import matplotlib
matplotlib.use('Qt5Agg')  # Use Qt5 backend for matplotlib
import matplotlib.dates
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from .arduino_connection import ArduinoConnection
from .mock_arduino import MockArduinoConnection
from .data_parser import DataParser
from .data_manager import DataManager


class DataUpdateSignal(QObject):
    """Signal for thread-safe data updates."""
    data_received = Signal()
    log_message = Signal(str)


class TemperatureMonitorWindow(QMainWindow):
    """Main window for temperature monitoring application."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Temperature Monitor - QtPy")
        self.setGeometry(100, 100, 1400, 900)
        
        # Application state
        self.arduino_conn: Optional[ArduinoConnection] = None
        self.data_manager: Optional[DataManager] = None
        self.parser = DataParser()
        self.is_connected = False
        self.is_running = False
        self.is_recording = False
        self.saw_header = False
        self.reading_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.output_folder = "."
        
        # Sensor visibility toggles
        self.show_ambient = True
        self.show_sensor1 = True
        self.show_sensor2 = True
        self.show_sensor3 = True
        self.show_sensor4 = True
        
        # Signals for thread-safe updates
        self.update_signal = DataUpdateSignal()
        self.update_signal.data_received.connect(self.update_display, Qt.QueuedConnection)
        self.update_signal.data_received.connect(self.update_graph, Qt.QueuedConnection)
        self.update_signal.log_message.connect(self.add_log_message, Qt.QueuedConnection)
        
        # Setup UI
        self.setup_ui()
        
        # Setup update timer for graph
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_graph)
        self.update_timer.start(500)  # Update every 500ms
        
        # Setup connection monitoring timer
        self.connection_monitor_timer = QTimer()
        self.connection_monitor_timer.timeout.connect(self.check_connection_status)
        self.connection_monitor_timer.start(2000)  # Check every 2 seconds
        
        # Auto-reconnect flag
        self.last_known_port = None
        
    def setup_ui(self):
        """Setup the user interface."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        
        # Left sidebar
        sidebar = self.create_sidebar()
        main_layout.addWidget(sidebar, 0)
        
        # Right side - tabs for graph and terminal
        tabs = QTabWidget()
        tabs.addTab(self.create_graph_tab(), "📊 Graph")
        tabs.addTab(self.create_terminal_tab(), "📟 Terminal")
        main_layout.addWidget(tabs, 1)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Apply dark theme
        self.apply_dark_theme()
    
    def create_sidebar(self) -> QWidget:
        """Create the sidebar with connection controls."""
        sidebar = QWidget()
        sidebar.setFixedWidth(300)
        sidebar.setStyleSheet("background-color: rgba(2, 44, 34, 0.5);")
        layout = QVBoxLayout(sidebar)
        layout.setSpacing(10)
        
        # Connection settings group
        conn_group = QGroupBox("⚙️ Connection Settings")
        conn_layout = QVBoxLayout()
        
        # Mock mode checkbox
        self.mock_checkbox = QCheckBox("🧪 Use Mock Mode")
        self.mock_checkbox.setToolTip("Enable to test without physical Arduino")
        conn_layout.addWidget(self.mock_checkbox)
        
        # Baud rate
        baud_layout = QHBoxLayout()
        baud_layout.addWidget(QLabel("Baud Rate:"))
        self.baud_spinbox = QSpinBox()
        self.baud_spinbox.setRange(9600, 115200)
        self.baud_spinbox.setValue(115200)
        self.baud_spinbox.setSingleStep(9600)
        baud_layout.addWidget(self.baud_spinbox)
        conn_layout.addLayout(baud_layout)
        
        # Port selection dropdown
        port_layout = QHBoxLayout()
        port_layout.addWidget(QLabel("Port:"))
        self.port_combo = QComboBox()
        self.port_combo.setEditable(False)
        self.port_combo.setToolTip("Select serial port (auto-detected)")
        self.refresh_ports()
        port_layout.addWidget(self.port_combo)
        conn_layout.addLayout(port_layout)
        
        # Refresh ports button
        refresh_btn = QPushButton("🔄 Refresh Ports")
        refresh_btn.clicked.connect(self.refresh_ports)
        conn_layout.addWidget(refresh_btn)
        
        # Port info label
        self.port_label = QLabel("Status: Not connected")
        self.port_label.setWordWrap(True)
        conn_layout.addWidget(self.port_label)
        
        # Auto-reconnect checkbox
        self.auto_reconnect_cb = QCheckBox("🔄 Auto-reconnect")
        self.auto_reconnect_cb.setChecked(True)
        self.auto_reconnect_cb.setToolTip("Automatically reconnect when device is reconnected")
        conn_layout.addWidget(self.auto_reconnect_cb)
        
        # Connect/Disconnect button
        self.connect_btn = QPushButton("🔌 Connect")
        self.connect_btn.clicked.connect(self.toggle_connection)
        conn_layout.addWidget(self.connect_btn)
        
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)
        
        # Output folder group
        folder_group = QGroupBox("📁 Data Logs Folder")
        folder_layout = QVBoxLayout()
        
        self.folder_label = QLabel("Current: .")
        self.folder_label.setWordWrap(True)
        folder_layout.addWidget(self.folder_label)
        
        browse_btn = QPushButton("📂 Browse")
        browse_btn.clicked.connect(self.browse_output_folder)
        folder_layout.addWidget(browse_btn)
        
        folder_group.setLayout(folder_layout)
        layout.addWidget(folder_group)
        
        # Monitoring controls
        monitor_group = QGroupBox("🔄 Monitoring")
        monitor_layout = QVBoxLayout()
        
        self.monitor_btn = QPushButton("Start Monitoring")
        self.monitor_btn.clicked.connect(self.toggle_monitoring)
        monitor_layout.addWidget(self.monitor_btn)
        
        # Restart/Clear button
        self.restart_btn = QPushButton("🔄 Restart & Clear")
        self.restart_btn.setToolTip("Clear all data and restart monitoring")
        self.restart_btn.clicked.connect(self.restart_monitoring)
        self.restart_btn.setEnabled(False)
        monitor_layout.addWidget(self.restart_btn)
        
        monitor_group.setLayout(monitor_layout)
        layout.addWidget(monitor_group)
        
        # Recording controls
        record_group = QGroupBox("📹 Recording")
        record_layout = QVBoxLayout()
        
        self.record_btn = QPushButton("🔴 Start Recording")
        self.record_btn.clicked.connect(self.toggle_recording)
        self.record_btn.setEnabled(False)
        record_layout.addWidget(self.record_btn)
        
        self.recording_status = QLabel("Not recording")
        record_layout.addWidget(self.recording_status)
        
        record_group.setLayout(record_layout)
        layout.addWidget(record_group)
        
        # Statistics
        stats_group = QGroupBox("📊 Statistics")
        stats_layout = QVBoxLayout()
        
        self.readings_label = QLabel("Total Readings: 0")
        stats_layout.addWidget(self.readings_label)
        
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        layout.addStretch()
        
        return sidebar
    
    def create_graph_tab(self) -> QWidget:
        """Create the graph tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Controls for sensor visibility
        controls_layout = QHBoxLayout()
        
        self.ambient_cb = QCheckBox("Ambient")
        self.ambient_cb.setChecked(True)
        self.ambient_cb.stateChanged.connect(self.update_graph)
        controls_layout.addWidget(self.ambient_cb)
        
        self.sensor1_cb = QCheckBox("Sensor 1")
        self.sensor1_cb.setChecked(True)
        self.sensor1_cb.stateChanged.connect(self.update_graph)
        controls_layout.addWidget(self.sensor1_cb)
        
        self.sensor2_cb = QCheckBox("Sensor 2")
        self.sensor2_cb.setChecked(True)
        self.sensor2_cb.stateChanged.connect(self.update_graph)
        controls_layout.addWidget(self.sensor2_cb)
        
        self.sensor3_cb = QCheckBox("Sensor 3")
        self.sensor3_cb.setChecked(True)
        self.sensor3_cb.stateChanged.connect(self.update_graph)
        controls_layout.addWidget(self.sensor3_cb)
        
        self.sensor4_cb = QCheckBox("Sensor 4")
        self.sensor4_cb.setChecked(True)
        self.sensor4_cb.stateChanged.connect(self.update_graph)
        controls_layout.addWidget(self.sensor4_cb)
        
        controls_layout.addStretch()
        
        # Max points control
        max_points_layout = QHBoxLayout()
        max_points_layout.addWidget(QLabel("Max Points:"))
        self.max_points_spinbox = QSpinBox()
        self.max_points_spinbox.setRange(100, 10000)
        self.max_points_spinbox.setValue(1000)
        self.max_points_spinbox.setSingleStep(100)
        max_points_layout.addWidget(self.max_points_spinbox)
        controls_layout.addLayout(max_points_layout)
        
        layout.addLayout(controls_layout)
        
        # Matplotlib figure
        self.figure = Figure(figsize=(12, 6), facecolor='#022c22')
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111)
        self.ax.set_facecolor('#022c22')
        self.ax.tick_params(colors='#00ff88')
        self.ax.set_xlabel('Time', color='#00ff88')
        self.ax.set_ylabel('Temperature (°C)', color='#00ff88')
        self.ax.set_title('Temperature Monitoring', color='#00ff88')
        self.ax.grid(True, alpha=0.3, color='#00ff88')
        self.figure.tight_layout()
        
        layout.addWidget(self.canvas)
        
        # Current values display
        values_layout = QHBoxLayout()
        self.ambient_value = QLabel("Ambient: --")
        self.sensor1_value = QLabel("S1: --")
        self.sensor2_value = QLabel("S2: --")
        self.sensor3_value = QLabel("S3: --")
        self.sensor4_value = QLabel("S4: --")
        
        for label in [self.ambient_value, self.sensor1_value, self.sensor2_value, 
                      self.sensor3_value, self.sensor4_value]:
            label.setStyleSheet("color: #00ff88; font-weight: bold;")
            values_layout.addWidget(label)
        
        values_layout.addStretch()
        layout.addLayout(values_layout)
        
        return widget
    
    def create_terminal_tab(self) -> QWidget:
        """Create the terminal/logs tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Terminal display
        self.terminal = QTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setFont(QFont("Courier", 9))
        self.terminal.setStyleSheet("""
            background-color: #022c22;
            color: #00ff88;
            border: 1px solid #00ff88;
        """)
        layout.addWidget(self.terminal)
        
        # Clear button
        clear_btn = QPushButton("Clear Logs")
        clear_btn.clicked.connect(self.clear_logs)
        layout.addWidget(clear_btn)
        
        return widget
    
    def apply_dark_theme(self):
        """Apply dark theme to the application."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: rgba(2, 44, 34, 0.95);
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #00ff88;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                color: #00ff88;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QPushButton {
                background-color: rgba(0, 255, 136, 0.2);
                color: #00ff88;
                border: 1px solid rgba(0, 255, 136, 0.5);
                padding: 5px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: rgba(0, 255, 136, 0.3);
                border: 1px solid rgba(0, 255, 136, 0.8);
            }
            QPushButton:pressed {
                background-color: rgba(0, 255, 136, 0.4);
            }
            QPushButton:disabled {
                background-color: rgba(0, 255, 136, 0.1);
                color: rgba(0, 255, 136, 0.5);
            }
            QLabel {
                color: #00ff88;
            }
            QSpinBox, QLineEdit, QComboBox {
                background-color: rgba(2, 44, 34, 0.8);
                color: #00ff88;
                border: 1px solid rgba(0, 255, 136, 0.5);
                padding: 3px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: rgba(2, 44, 34, 0.95);
                color: #00ff88;
                selection-background-color: rgba(0, 255, 136, 0.3);
            }
            QCheckBox {
                color: #00ff88;
            }
            QTabWidget::pane {
                border: 1px solid #00ff88;
                background-color: rgba(2, 44, 34, 0.3);
            }
            QTabBar::tab {
                background-color: rgba(0, 255, 136, 0.2);
                color: #00ff88;
                padding: 8px 16px;
                border: 1px solid rgba(0, 255, 136, 0.5);
            }
            QTabBar::tab:selected {
                background-color: rgba(0, 255, 136, 0.3);
            }
        """)
    
    def toggle_connection(self):
        """Toggle Arduino connection."""
        if not self.is_connected:
            self.connect_arduino()
        else:
            self.disconnect_arduino()
    
    def refresh_ports(self):
        """Refresh the list of available ports (tests each port for connectivity)."""
        self.port_combo.clear()
        self.port_combo.addItem("Auto-detect", None)
        
        try:
            baud = self.baud_spinbox.value()
            # Use list_connectable_ports which tests each port
            ports = ArduinoConnection.list_connectable_ports(baud=baud)
            
            if ports:
                for port_name, description in ports:
                    self.port_combo.addItem(f"{port_name} - {description}", port_name)
                self.add_log_message(f"Found {len(ports)} connectable port(s)")
            else:
                self.port_combo.addItem("No connectable ports found", None)
                self.add_log_message("⚠️ No connectable ports found")
        except Exception as e:
            self.add_log_message(f"Error refreshing ports: {e}")
    
    def connect_arduino(self):
        """Connect to Arduino."""
        try:
            baud = self.baud_spinbox.value()
            use_mock = self.mock_checkbox.isChecked()
            
            if use_mock:
                self.arduino_conn = MockArduinoConnection(None, baud)
            else:
                # Get selected port or use auto-detect
                selected_port = self.port_combo.currentData()
                if selected_port:
                    self.arduino_conn = ArduinoConnection(selected_port, baud)
                else:
                    self.arduino_conn = ArduinoConnection(None, baud)
            
            if self.arduino_conn.connect():
                self.is_connected = True
                self.saw_header = False
                self.last_known_port = self.arduino_conn.port
                self.data_manager = DataManager(output_file=None)
                self.connect_btn.setText("Disconnect")
                self.port_label.setText(f"Status: Connected to {self.arduino_conn.port}")
                self.status_bar.showMessage("Connected")
                self.add_log_message(f"✅ Connected successfully to {self.arduino_conn.port}")
                self.restart_btn.setEnabled(True)
            else:
                QMessageBox.warning(self, "Connection Failed", 
                                  "Failed to connect to Arduino. Please check your connection.")
        except Exception as e:
            QMessageBox.critical(self, "Connection Error", f"Error: {e}")
    
    def disconnect_arduino(self):
        """Disconnect from Arduino."""
        try:
            if self.is_running:
                self.stop_monitoring()
        except Exception as e:
            print(f"Error stopping monitoring during disconnect: {e}")
        
        try:
            if self.is_recording:
                self.stop_recording()
        except Exception as e:
            print(f"Error stopping recording during disconnect: {e}")
        
        try:
            if self.arduino_conn:
                self.arduino_conn.disconnect()
                self.arduino_conn = None
        except Exception as e:
            print(f"Error disconnecting Arduino: {e}")
            self.arduino_conn = None
        
        try:
            if self.data_manager:
                self.data_manager.close()
                self.data_manager = None
        except Exception as e:
            print(f"Error closing data manager: {e}")
        
        self.is_connected = False
        self.last_known_port = None
        
        try:
            self.connect_btn.setText("🔌 Connect")
            self.port_label.setText("Status: Not connected")
            self.status_bar.showMessage("Disconnected")
            self.add_log_message("Disconnected")
            self.restart_btn.setEnabled(False)
        except Exception as e:
            print(f"Error updating UI during disconnect: {e}")
    
    def toggle_monitoring(self):
        """Toggle data monitoring."""
        if not self.is_running:
            self.start_monitoring()
        else:
            self.stop_monitoring()
    
    def start_monitoring(self):
        """Start data monitoring."""
        if not self.is_connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Arduino first.")
            return
        
        # Ensure data_manager is initialized
        if not self.data_manager:
            self.data_manager = DataManager(output_file=None)
            self.add_log_message("📊 Data manager initialized")
        
        self.is_running = True
        self.stop_event.clear()
        self.saw_header = False  # Reset header flag
        self.monitor_btn.setText("Stop Monitoring")
        self.record_btn.setEnabled(True)
        self.status_bar.showMessage("Monitoring...")
        
        # Verify connection is still valid
        if self.arduino_conn and hasattr(self.arduino_conn, 'ser'):
            if self.arduino_conn.ser and self.arduino_conn.ser.is_open:
                self.add_log_message(f"✅ Connection verified: {self.arduino_conn.port} @ {self.arduino_conn.baud} baud")
            else:
                self.add_log_message("⚠️ Serial port is not open!")
                self.is_running = False
                return
        else:
            self.add_log_message("⚠️ No valid connection!")
            self.is_running = False
            return
        
        # Start reading thread
        self.reading_thread = threading.Thread(
            target=self.read_data_loop,
            daemon=True
        )
        self.reading_thread.start()
        self.add_log_message("🟢 Monitoring started - waiting for data...")
    
    def stop_monitoring(self):
        """Stop data monitoring."""
        try:
            self.is_running = False
            self.stop_event.set()
            
            if self.reading_thread:
                try:
                    self.reading_thread.join(timeout=1.0)
                except Exception as e:
                    print(f"Error joining reading thread: {e}")
            
            try:
                self.monitor_btn.setText("Start Monitoring")
                self.record_btn.setEnabled(False)
                self.status_bar.showMessage("Monitoring stopped")
                self.add_log_message("Monitoring stopped")
            except Exception as e:
                print(f"Error updating UI during stop: {e}")
            
            # Save data if recording
            try:
                if self.data_manager and self.data_manager.is_recording:
                    self.data_manager.stop_recording()
                    if self.data_manager.csv_file:
                        self.data_manager.csv_file.flush()
                        import os
                        os.fsync(self.data_manager.csv_file.fileno())
            except Exception as e:
                print(f"Error saving data during stop: {e}")
        except Exception as e:
            print(f"Error in stop_monitoring: {e}")
            import traceback
            traceback.print_exc()
    
    def restart_monitoring(self):
        """Restart monitoring by clearing all data and starting fresh."""
        reply = QMessageBox.question(
            self, 
            "Restart Monitoring",
            "This will clear all current data and graphs. Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # Stop monitoring if running
            was_running = self.is_running
            if self.is_running:
                self.stop_monitoring()
            
            # Clear all data
            if self.data_manager:
                # Save current recording if active
                if self.is_recording:
                    self.stop_recording()
                
                self.data_manager.clear()
                self.add_log_message("🔄 All data cleared")
            
            # Clear terminal
            self.terminal.clear()
            
            # Clear graph
            self.ax.clear()
            self.ax.set_facecolor('#022c22')
            self.ax.tick_params(colors='#00ff88')
            self.ax.set_xlabel('Time', color='#00ff88')
            self.ax.set_ylabel('Temperature (°C)', color='#00ff88')
            self.ax.set_title('Temperature Monitoring', color='#00ff88')
            self.ax.grid(True, alpha=0.3, color='#00ff88')
            self.canvas.draw()
            
            # Reset values display
            self.ambient_value.setText("Ambient: --")
            self.sensor1_value.setText("S1: --")
            self.sensor2_value.setText("S2: --")
            self.sensor3_value.setText("S3: --")
            self.sensor4_value.setText("S4: --")
            self.readings_label.setText("Total Readings: 0")
            
            # Reset header flag
            self.saw_header = False
            
            # Restart monitoring if it was running
            if was_running and self.is_connected:
                self.start_monitoring()
                self.add_log_message("🔄 Monitoring restarted with fresh data")
    
    def read_data_loop(self):
        """Background thread for reading data."""
        saw_header = False
        consecutive_empty_reads = 0
        max_empty_reads = 100  # Log warning after 100 empty reads (5 seconds)
        
        self.add_log_message("🟢 Data reading loop started")
        
        while not self.stop_event.is_set():
            if self.arduino_conn:
                try:
                    use_mock = isinstance(self.arduino_conn, MockArduinoConnection)
                    
                    # Check for disconnection (only for real connections)
                    if not use_mock:
                        if not self.is_port_available(self.arduino_conn.port):
                            # Port disconnected
                            self.update_signal.log_message.emit("⚠️ Device disconnected!")
                            self.update_signal.data_received.emit()  # Trigger UI update
                            break
                    
                    # Try to read data - be more aggressive about reading
                    line = None
                    if use_mock:
                        # Mock mode - always try to read
                        line = self.arduino_conn.read_line()
                    else:
                        # Real connection - always try to read (readline will timeout if no data)
                        # This is more reliable than checking has_data() first
                        line = self.arduino_conn.read_line()
                        
                        if not line:
                            consecutive_empty_reads += 1
                            if consecutive_empty_reads >= max_empty_reads:
                                self.add_log_message(f"⚠️ No data received for {max_empty_reads * 0.05:.1f} seconds. Check Arduino connection.")
                                # Also check connection status
                                if not self.arduino_conn.connected:
                                    self.add_log_message("⚠️ Connection lost!")
                                    break
                                consecutive_empty_reads = 0  # Reset counter
                    
                    if line:
                        consecutive_empty_reads = 0  # Reset counter on successful read
                        
                        # Debug: log raw line (first few lines only)
                        if not saw_header:
                            self.add_log_message(f"📥 Raw data received: {line[:100]}")
                            self.add_log_message(f"   Line length: {len(line)}, bytes: {len(line.encode())}")
                        
                        # Check for header
                        if not saw_header and self.parser.is_header(line):
                            saw_header = True
                            self.add_log_message(f"✅ Header detected: {line}")
                            continue
                        
                        # Parse data - try 5 values first
                        parsed = self.parser.parse_five_values(line)
                        if parsed:
                            ambient, s1, s2, s3, s4 = parsed
                            if self.data_manager:
                                self.data_manager.add_reading(ambient, s1, s2, s3, s4)
                                reading = self.data_manager.get_latest()
                                if reading:
                                    record_indicator = "🔴 REC" if self.is_recording else ""
                                    log_msg = (f"{reading.timestamp.strftime('%Y-%m-%d %H:%M:%S')} "
                                             f"Amb:{ambient:.2f} S1:{s1:.2f} S2:{s2:.2f} "
                                             f"S3:{s3:.2f} S4:{s4:.2f} {record_indicator}")
                                    self.add_log_message(log_msg)
                                # Emit signal to update UI (both display and graph)
                                self.update_signal.data_received.emit()
                        else:
                            # Try 2-value format
                            parsed = self.parser.parse_two_values(line)
                            if parsed:
                                amb, t1 = parsed
                                if self.data_manager:
                                    self.data_manager.add_reading(amb, t1, t1, t1, t1)
                                    reading = self.data_manager.get_latest()
                                    if reading:
                                        log_msg = (f"{reading.timestamp.strftime('%Y-%m-%d %H:%M:%S')} "
                                                 f"Amb:{amb:.2f} S1:{t1:.2f}")
                                        self.add_log_message(log_msg)
                                    # Emit signal to update UI (both display and graph)
                                    self.update_signal.data_received.emit()
                            else:
                                # Log unparseable lines for debugging
                                if not saw_header or len(line.strip()) > 5:
                                    self.add_log_message(f"⚠️ Could not parse line: {repr(line[:80])}")
                                    # Debug: show what we tried to parse
                                    parts = line.split(',')
                                    self.add_log_message(f"   Split into {len(parts)} parts: {parts[:5]}")
                                    # Check if it's just whitespace
                                    if line.strip():
                                        self.add_log_message(f"   First char: {repr(line[0]) if line else 'empty'}, Last char: {repr(line[-1]) if line else 'empty'}")
                except (OSError, IOError, serial.SerialException) as e:
                    # Connection error - device disconnected
                    error_msg = f"⚠️ Connection error: {e}"
                    try:
                        self.update_signal.log_message.emit(error_msg)
                    except Exception:
                        print(error_msg)
                    # Mark as disconnected and exit thread gracefully
                    self.is_connected = False
                    self.is_running = False
                    break
                except Exception as e:
                    # Log error but don't crash
                    error_msg = f"❌ Error reading data: {e}"
                    try:
                        self.add_log_message(error_msg)
                    except Exception:
                        print(error_msg)
                    # Continue trying instead of breaking
                    time.sleep(0.1)
            else:
                # No connection - exit thread
                try:
                    self.add_log_message("⚠️ No Arduino connection available")
                except Exception:
                    print("⚠️ No Arduino connection available")
                break
            
            time.sleep(0.05)
        
        # Clean exit
        try:
            self.add_log_message("🛑 Data reading loop stopped")
        except Exception:
            print("🛑 Data reading loop stopped")
        
        # Update UI state on main thread
        try:
            self.update_signal.data_received.emit()
        except Exception:
            pass
    
    def is_port_available(self, port: str) -> bool:
        """Check if a serial port is still available and connectable."""
        if not port:
            return False
        try:
            # Test if the port can be connected to
            baud = self.baud_spinbox.value()
            return ArduinoConnection.test_port_connection(port, baud)
        except Exception:
            return False
    
    def check_connection_status(self):
        """Periodically check connection status and handle disconnection/reconnection."""
        try:
            if not self.is_connected or self.mock_checkbox.isChecked():
                return
            
            if not self.arduino_conn:
                return
            
            # Check if port is still available
            current_port = self.arduino_conn.port
            if current_port:
                try:
                    port_available = self.is_port_available(current_port)
                except Exception as e:
                    # Error checking port - assume disconnected
                    print(f"Error checking port availability: {e}")
                    port_available = False
                
                if not port_available:
                    # Port disconnected - handle gracefully
                    try:
                        if self.is_running:
                            self.stop_monitoring()
                    except Exception as e:
                        print(f"Error stopping monitoring: {e}")
                    
                    try:
                        self.is_connected = False
                        if self.arduino_conn:
                            self.arduino_conn.disconnect()
                        self.arduino_conn = None
                    except Exception as e:
                        print(f"Error disconnecting: {e}")
                        self.arduino_conn = None
                    
                    # Show disconnection dialog (on main thread)
                    try:
                        QMessageBox.warning(
                            self,
                            "Device Disconnected",
                            f"⚠️ The device on port {current_port} has been disconnected.\n\n"
                            f"Monitoring has been stopped.\n"
                            f"{'Auto-reconnect is enabled. Will attempt to reconnect when device is available.' if self.auto_reconnect_cb.isChecked() else 'Enable auto-reconnect to automatically reconnect when device is available.'}"
                        )
                    except Exception as e:
                        print(f"Error showing dialog: {e}")
                    
                    # Update UI safely
                    try:
                        self.connect_btn.setText("🔌 Connect")
                        self.port_label.setText(f"Status: Disconnected (was {current_port})")
                        self.status_bar.showMessage("⚠️ Device disconnected")
                        self.add_log_message(f"⚠️ Device disconnected from {current_port}")
                        self.restart_btn.setEnabled(False)
                    except Exception as e:
                        print(f"Error updating UI: {e}")
                    
                    # Refresh ports list
                    try:
                        self.refresh_ports()
                    except Exception as e:
                        print(f"Error refreshing ports: {e}")
                    
                    # Auto-reconnect if enabled
                    if self.auto_reconnect_cb.isChecked() and self.last_known_port:
                        try:
                            self.attempt_auto_reconnect()
                        except Exception as e:
                            print(f"Error attempting auto-reconnect: {e}")
            else:
                # Check if we should attempt reconnection (was disconnected, now available)
                if not self.is_connected and self.auto_reconnect_cb.isChecked() and self.last_known_port:
                    try:
                        if self.is_port_available(self.last_known_port):
                            self.attempt_auto_reconnect()
                    except Exception as e:
                        print(f"Error checking for reconnection: {e}")
        except Exception as e:
            # Catch any unexpected errors to prevent app crash
            print(f"Error in check_connection_status: {e}")
            import traceback
            traceback.print_exc()
    
    def attempt_auto_reconnect(self):
        """Attempt to automatically reconnect to the last known port."""
        if not self.last_known_port:
            return
        
        if not self.is_port_available(self.last_known_port):
            return
        
        try:
            self.add_log_message(f"🔄 Attempting auto-reconnect to {self.last_known_port}...")
            baud = self.baud_spinbox.value()
            self.arduino_conn = ArduinoConnection(self.last_known_port, baud)
            
            if self.arduino_conn.connect():
                self.is_connected = True
                self.connect_btn.setText("Disconnect")
                self.port_label.setText(f"Status: Reconnected to {self.last_known_port}")
                self.status_bar.showMessage("✅ Auto-reconnected")
                self.add_log_message(f"✅ Auto-reconnected to {self.last_known_port}")
                self.restart_btn.setEnabled(True)
                
                # Restart monitoring if it was running before
                if not self.is_running:
                    self.start_monitoring()
            else:
                self.add_log_message("⚠️ Auto-reconnect failed, will retry...")
        except Exception as e:
            self.add_log_message(f"⚠️ Auto-reconnect error: {e}")
    
    def toggle_recording(self):
        """Toggle data recording."""
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        """Start recording data to CSV."""
        if not self.data_manager:
            return
        
        # Close existing file if open
        if self.data_manager.csv_file:
            self.data_manager.csv_file.close()
            self.data_manager.csv_file = None
            self.data_manager.csv_writer = None
        
        # Create new file
        output_dir = Path(self.output_folder).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = output_dir / f"temps_{timestamp}.csv"
        self.data_manager.output_file = str(output_file)
        
        self.is_recording = True
        self.data_manager.start_recording()
        self.record_btn.setText("⏹️ Stop Recording")
        self.recording_status.setText(f"Recording to:\n{output_file.name}")
        self.status_bar.showMessage("🔴 Recording...")
        self.add_log_message(f"🔴 Recording started: {output_file.name}")
    
    def stop_recording(self):
        """Stop recording data to CSV."""
        if self.data_manager:
            self.is_recording = False
            self.data_manager.stop_recording()
            if self.data_manager.csv_file:
                self.data_manager.csv_file.flush()
                import os
                os.fsync(self.data_manager.csv_file.fileno())
        
        self.record_btn.setText("🔴 Start Recording")
        self.recording_status.setText("Not recording")
        self.status_bar.showMessage("Recording stopped")
        self.add_log_message("Recording stopped")
    
    def browse_output_folder(self):
        """Browse for output folder."""
        folder = QFileDialog.getExistingDirectory(
            self, "Select folder for CSV files", self.output_folder
        )
        if folder:
            self.output_folder = folder
            self.folder_label.setText(f"Current: {folder}")
    
    def update_display(self):
        """Update display elements."""
        if self.data_manager:
            count = len(self.data_manager.readings)
            self.readings_label.setText(f"Total Readings: {count}")
            
            latest = self.data_manager.get_latest()
            if latest:
                self.ambient_value.setText(f"Ambient: {latest.ambient:.2f}°C")
                self.sensor1_value.setText(f"S1: {latest.sensor1:.2f}°C")
                self.sensor2_value.setText(f"S2: {latest.sensor2:.2f}°C")
                self.sensor3_value.setText(f"S3: {latest.sensor3:.2f}°C")
                self.sensor4_value.setText(f"S4: {latest.sensor4:.2f}°C")
            else:
                # No data yet
                self.ambient_value.setText("Ambient: --")
                self.sensor1_value.setText("S1: --")
                self.sensor2_value.setText("S2: --")
                self.sensor3_value.setText("S3: --")
                self.sensor4_value.setText("S4: --")
    
    def update_graph(self):
        """Update the graph display."""
        try:
            if not self.data_manager or not self.data_manager.readings:
                # No data yet - show empty graph with labels
                self.ax.clear()
                self.ax.set_facecolor('#022c22')
                self.ax.tick_params(colors='#00ff88')
                self.ax.set_xlabel('Time', color='#00ff88')
                self.ax.set_ylabel('Temperature (°C)', color='#00ff88')
                self.ax.set_title('Temperature Monitoring - Waiting for data...', color='#00ff88')
                self.ax.grid(True, alpha=0.3, color='#00ff88')
                self.canvas.draw()
                return
            
            # Get visibility states
            show_ambient = self.ambient_cb.isChecked()
            show_s1 = self.sensor1_cb.isChecked()
            show_s2 = self.sensor2_cb.isChecked()
            show_s3 = self.sensor3_cb.isChecked()
            show_s4 = self.sensor4_cb.isChecked()
            
            # Get data
            timestamps, ambient_vals, s1_vals, s2_vals, s3_vals, s4_vals = \
                self.data_manager.get_timeseries_data()
            
            if not timestamps or len(timestamps) == 0:
                return
            
            # Limit to max points
            max_points = self.max_points_spinbox.value()
            if len(timestamps) > max_points:
                start_idx = len(timestamps) - max_points
                timestamps = timestamps[start_idx:]
                ambient_vals = ambient_vals[start_idx:]
                s1_vals = s1_vals[start_idx:]
                s2_vals = s2_vals[start_idx:]
                s3_vals = s3_vals[start_idx:]
                s4_vals = s4_vals[start_idx:]
            
            # Convert timestamps to numeric for plotting
            time_nums = matplotlib.dates.date2num(timestamps)
            
            # Clear and redraw
            self.ax.clear()
            self.ax.set_facecolor('#022c22')
            self.ax.tick_params(colors='#00ff88')
            self.ax.set_xlabel('Time', color='#00ff88')
            self.ax.set_ylabel('Temperature (°C)', color='#00ff88')
            self.ax.set_title(f'Temperature Monitoring ({len(timestamps)} points)', color='#00ff88')
            self.ax.grid(True, alpha=0.3, color='#00ff88')
            
            # Plot data
            has_any_data = False
            if show_ambient and len(ambient_vals) > 0:
                self.ax.plot(time_nums, ambient_vals, label='Ambient', color='#00ff88', linewidth=2)
                has_any_data = True
            if show_s1 and len(s1_vals) > 0:
                self.ax.plot(time_nums, s1_vals, label='Sensor 1', color='#00ccff', linewidth=2)
                has_any_data = True
            if show_s2 and len(s2_vals) > 0:
                self.ax.plot(time_nums, s2_vals, label='Sensor 2', color='#ff8800', linewidth=2)
                has_any_data = True
            if show_s3 and len(s3_vals) > 0:
                self.ax.plot(time_nums, s3_vals, label='Sensor 3', color='#ff00ff', linewidth=2)
                has_any_data = True
            if show_s4 and len(s4_vals) > 0:
                self.ax.plot(time_nums, s4_vals, label='Sensor 4', color='#ffff00', linewidth=2)
                has_any_data = True
            
            if has_any_data:
                self.ax.legend(loc='upper left', facecolor=(2/255, 44/255, 34/255, 0.8), 
                              edgecolor='#00ff88', labelcolor='#00ff88')
            
            # Format x-axis as time
            if len(time_nums) > 0:
                self.ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter('%H:%M:%S'))
                self.figure.autofmt_xdate()
            
            self.canvas.draw()
        except Exception as e:
            # Log error but don't crash
            print(f"Error updating graph: {e}")
            import traceback
            traceback.print_exc()
    
    def add_log_message(self, message: str):
        """Add a message to the terminal log (thread-safe)."""
        # Check if terminal exists (may not be created during initialization)
        if not hasattr(self, 'terminal') or self.terminal is None:
            # Just print to console if terminal not ready yet
            print(f"[LOG] {message}")
            return
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        # Use moveCursor and insertPlainText to avoid QTextCursor warning
        try:
            cursor = self.terminal.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            cursor.insertText(log_entry)
            self.terminal.setTextCursor(cursor)
            
            # Auto-scroll to bottom
            scrollbar = self.terminal.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
        except Exception as e:
            # Fallback to simple append if cursor method fails
            try:
                self.terminal.append(log_entry.strip())
            except Exception:
                print(f"[LOG] {message}")
    
    def clear_logs(self):
        """Clear terminal logs."""
        self.terminal.clear()
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.is_running:
            self.stop_monitoring()
        
        if self.is_recording:
            self.stop_recording()
        
        if self.is_connected:
            self.disconnect_arduino()
        
        event.accept()

