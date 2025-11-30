"""Main entry point for Temperature Monitor Application."""
import sys
import os
from qtpy.QtWidgets import QApplication

# Suppress Qt warnings (optional - comment out if you want to see warnings)
try:
    from qtpy.QtCore import qInstallMessageHandler, QtMsgType
    
    def qt_message_handler(msg_type, context, message):
        """Suppress harmless Qt warnings."""
        if msg_type == QtMsgType.QtWarningMsg:
            # Suppress QTextCursor and QSocketNotifier warnings
            if "QTextCursor" in message or "QSocketNotifier" in message:
                return  # Suppress these specific warnings
        # Print other messages normally
        print(f"Qt {msg_type.name}: {message}")
    
    # Install message handler to suppress warnings
    qInstallMessageHandler(qt_message_handler)
except (ImportError, AttributeError):
    # If message handler not available, just continue without suppressing warnings
    pass

from src.main_window import TemperatureMonitorWindow


def main():
    """Run the temperature monitor application."""
    app = QApplication(sys.argv)
    
    # Set application properties
    app.setApplicationName("Temperature Monitor")
    app.setOrganizationName("TempMonApp")
    
    # Create and show main window
    window = TemperatureMonitorWindow()
    window.show()
    
    # Run event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
