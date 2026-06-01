import os
import sys


def get_base_dir() -> str:
    """Returns the directory next to the .exe (or the script directory in dev mode)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def launched_standalone() -> bool:
    """True if the exe was double-clicked (owns its own console window)."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        import ctypes
        # GetConsoleProcessList returns how many processes share this console.
        # If only 1 (us), the console was created for us = double-click launch.
        buf = (ctypes.c_uint * 2)()
        n = ctypes.windll.kernel32.GetConsoleProcessList(buf, 2)
        return n == 1
    except Exception:
        return False
