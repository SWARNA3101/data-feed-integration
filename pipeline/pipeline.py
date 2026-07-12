"""
pipeline.py

Orchestrates the transformation stage:
  1. Read each source's raw JSON (written by the Node.js fetchers)
  2. Validate against its Pydantic schema
  3. Transform valid payloads into the common normalized record format
  4. Write normalized records to pipeline/normalized/normalized_latest.json
  5. Log a per-source health summary (used later by the report generator)

Run standalone:
    python pipeline/pipeline.py
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml

from validators import validate_payload
from transformers import TRANSFORMER_REGISTRY

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "sources.yaml"
RAW_DIR = BASE_DIR / "pipeline" / "raw"
NORMALIZED_DIR = BASE_DIR / "pipeline" / "normalized"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(exist_ok=True)
NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "pipeline.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("pipeline")


def load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def load_raw_payload(source_name: str) -> dict | None:
    raw_file = RAW_DIR / f"{source_name}_latest.json"
    if not raw_file.exists():
        logger.error(f"[{source_name}] raw file not found: {raw_file}")
        return None
    with open(raw_file, "r") as f:
        return json.load(f)


def run_pipeline() -> dict:
    config = load_config()
    all_normalized = []
    health = {}

    for source_name, source_cfg in config["sources"].items():
        domain = source_cfg["domain"]
        schema_name = source_cfg["schema"]

        raw_envelope = load_raw_payload(source_name)
        if raw_envelope is None:
            health[source_name] = {"status": "missing_data", "records": 0}
            continue

        if raw_envelope.get("status") != "ok":
            logger.error(f"[{source_name}] fetch failed upstream: {raw_envelope.get('error')}")
            health[source_name] = {"status": "fetch_failed", "records": 0, "error": raw_envelope.get("error")}
            continue

        data = raw_envelope["data"]

        validation = validate_payload(source_name, schema_name, data)
        if not validation.is_valid:
            logger.error(f"[{source_name}] validation failed: {validation.error}")
            health[source_name] = {"status": "validation_failed", "records": 0, "error": validation.error}
            continue

        transformer = TRANSFORMER_REGISTRY.get(source_name)
        if transformer is None:
            logger.error(f"[{source_name}] no transformer registered")
            health[source_name] = {"status": "no_transformer", "records": 0}
            continue

        try:
            records = transformer(source_name, domain, data)
            all_normalized.extend(records)
            health[source_name] = {"status": "ok", "records": len(records)}
            logger.info(f"[{source_name}] transformed {len(records)} records")
        except Exception as e:
            logger.error(f"[{source_name}] transform error: {e}")
            health[source_name] = {"status": "transform_error", "records": 0, "error": str(e)}

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(all_normalized),
        "records": all_normalized,
        "source_health": health,
    }

    out_path = NORMALIZED_DIR / "normalized_latest.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)

    logger.info(f"Pipeline run complete: {len(all_normalized)} records written to {out_path}")
    return output


if __name__ == "__main__":
    result = run_pipeline()
    print(f"Normalized {result['record_count']} records.")
    print("Source health:")
    for src, info in result["source_health"].items():
        print(f"  {src}: {info['status']} ({info['records']} records)")
