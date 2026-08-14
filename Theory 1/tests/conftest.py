from __future__ import annotations

import sys
from pathlib import Path


THEORY_ROOT = Path(__file__).resolve().parents[1]
if str(THEORY_ROOT) not in sys.path:
    sys.path.insert(0, str(THEORY_ROOT))
