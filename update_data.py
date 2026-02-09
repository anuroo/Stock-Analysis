"""Sample weekly data refresh job.

This script is invoked by the Azure DevOps schedule. Replace the placeholder
logic with your actual industry/stock metric computations.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = ROOT_DIR / "metadata.json"


def run() -> None:
    # Placeholder computations
    metrics = {
        "industry_metrics": {"outperforming_sectors": 8},
        "stock_metrics": {"outperforming_stocks": 136},
    }

    payload = {
        "last_updated_utc": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
    }

    OUTPUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Updated metadata at {OUTPUT_PATH}")


if __name__ == "__main__":
    run()
