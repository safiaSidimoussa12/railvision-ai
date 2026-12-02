import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("RAIL_JWT_SECRET", "test-secret-test-secret-123")
