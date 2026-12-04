"""Unit tests live in unit_tests/ because tests/ and the root test_*.py files are
manual hardware scripts (webcam, Viam robot, audio) that must not be collected.
Put modules/ and the repo root on sys.path."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "modules"))
sys.path.insert(0, str(ROOT))
