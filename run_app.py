"""Convenience script to run the application."""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    app_path = Path(__file__).parent / "main.py"
    subprocess.run([sys.executable, str(app_path)])

