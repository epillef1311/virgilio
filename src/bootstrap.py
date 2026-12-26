"""Load VIRGILIO from the adjacent package under python -I."""
from pathlib import Path
import sys

if __name__ != "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from virgilio.runtime import run
        from virgilio.access import Access
    finally:
        sys.path.pop(0)
