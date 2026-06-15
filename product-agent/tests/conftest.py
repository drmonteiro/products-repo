import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
PRODUTOS_ROOT = ROOT.parent
if str(PRODUTOS_ROOT) not in sys.path:
    sys.path.insert(0, str(PRODUTOS_ROOT))

# Load .env before any test reads settings
load_dotenv(ROOT / ".env")
