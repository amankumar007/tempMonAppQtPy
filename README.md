# Temperature Monitor Application (QtPy)

A modern desktop temperature monitoring application built with QtPy framework for Arduino devices with real-time visualization and data logging.

## Features

- 🔌 **Modular Architecture**: Separate modules for Arduino connection, data parsing, and data management
- 📊 **Interactive Graphs**: Real-time temperature visualization with toggle controls for each sensor
- 📟 **Terminal View**: Live log output showing all received data
- 🎨 **Custom Dark Theme**: Beautiful dark theme with custom color scheme (rgba(2, 44, 34, 1))
- 📁 **Data Logging**: Automatic CSV logging of all temperature readings
- 🔄 **Real-time Updates**: Live data streaming from Arduino
- 🖥️ **Desktop Application**: Native desktop app using QtPy (works with PyQt5/PySide2)

## Installation

1. Install dependencies:

```bash
uv sync
# or
pip install -e .
```

2. Make sure your Arduino is connected and note the serial port path.

## Usage

Run the application:

```bash
uv run python main.py
# or
python main.py
```

Or use the convenience script:

```bash
uv run python run_app.py
# or
python run_app.py
```

## Configuration

1. In the sidebar, enable "Mock Mode" if you want to test without a physical Arduino
2. Set the baud rate (default: 115200)
3. Click "Connect" to establish connection (auto-detects port)
4. Click "Start Monitoring" to begin data collection
5. Click "Start Recording" to save data to CSV files
6. Use the "Browse" button to select where CSV files should be saved

## Project Structure

```
TempMonApp2/
├── src/
│   ├── __init__.py
│   ├── main_window.py          # Main QtPy application window
│   ├── arduino_connection.py   # Serial connection handling
│   ├── data_parser.py          # Data parsing logic
│   ├── data_manager.py         # Data storage and management
│   └── mock_arduino.py         # Mock Arduino for testing
├── main.py                     # Application entry point
├── run_app.py                  # Convenience script
├── pyproject.toml              # Project dependencies
└── README.md                   # This file
```

## Modules

### ArduinoConnection

Handles serial communication with Arduino devices. Provides connection management and data reading capabilities with auto-detection.

### DataParser

Parses temperature data from serial lines. Handles header detection and value extraction. Supports both 2-value and 5-value formats.

### DataManager

Manages temperature readings storage, CSV logging, and data retrieval for visualization.

### MockArduinoConnection

Simulates Arduino serial connection for testing without a physical device. Generates realistic temperature data.

### TemperatureMonitorWindow

Main application window that orchestrates all components and provides the QtPy-based GUI interface.

## Data Format

The application expects data in the following format:

- Header line: `Ambient_Temperature, ...` (optional, will be skipped)
- Data lines: `25.5, 30.2, 32.1, 28.5, 35.0` (comma-separated values)
  - Format: ambient, sensor1, sensor2, sensor3, sensor4
  - Also supports 2-value format for backward compatibility: `25.5, 30.2`

## Features

### Connection Panel
- Auto-detect Arduino port
- Mock mode for testing
- Configurable baud rate
- Connection status display

### Graph View
- Real-time temperature plotting
- Toggle visibility for each sensor
- Adjustable max data points
- Color-coded sensor lines
- Auto-scrolling to latest data

### Terminal View
- Live log output
- Timestamped entries
- Recording indicator
- Clear logs functionality

### Recording
- Start/stop recording to CSV
- Automatic file naming with timestamp
- Custom output folder
- Data flush on stop

## Requirements

- Python >= 3.10
- qtpy >= 2.4.0
- matplotlib >= 3.10.7
- pyserial >= 3.5
- numpy >= 1.24.0

## License

None

