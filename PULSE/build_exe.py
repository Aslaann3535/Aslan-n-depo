"""PyInstaller ile EXE olusturur:  python build_exe.py   (Thonny'den de calisir)."""
import os
import subprocess
import sys

root = os.path.dirname(os.path.abspath(__file__))
os.chdir(root)
subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
subprocess.call([sys.executable, os.path.join("tools", "make_icon.py")])
subprocess.check_call([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "pulse.spec"])
print("\nTamam: dist/PULSE.exe")
