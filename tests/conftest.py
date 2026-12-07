import sys
from pathlib import Path

# make the in-repo package importable without installing its heavy optional deps
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "agentsmeristem"))
