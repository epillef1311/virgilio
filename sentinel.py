"""Compatibility entry point for the v0.1 Hub running with python -I."""
from pathlib import Path
import sys

if __name__ != "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from sentinel.runtime import run
        from sentinel.access import Access
    finally:
        sys.path.pop(0)
