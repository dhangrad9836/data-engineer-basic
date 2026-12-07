"""Land new export files in the lake, exactly once.

Rules this step enforces:
  * the lake is append-only: we copy bytes, we never edit or delete them
  * every file is hashed, so a re-sent file is skipped instead of duplicated
  * files are landed into a hive-style partition: lake/orders/dt=YYYY-MM-DD/

Run it with:  python -m src.ingest
"""

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import config

FILENAME_RE = re.compile(r"orders_(\d{4}-\d{2}-\d{2})")


def sha256_of(path: Path) -> str:
    """Content hash: identical bytes give an identical hash, whatever the name."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest() -> dict:
    if config.ORDER_MANIFEST_PATH.exists():
        return json.loads(config.ORDER_MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"files": {}}


def write_manifest(manifest: dict) -> None:
    config.LAKE_DIR.mkdir(parents=True, exist_ok=True)
    manifest["last_run_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    config.ORDER_MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def discover() -> list[Path]:
    """Every export file currently sitting in the drop zone."""
    return sorted(config.RAW_EXPORTS_DIR.glob("orders_*.csv"))


def land_file(path: Path, manifest: dict) -> Path | None:
    """Copy one file into the lake. Returns the new path, or None if already landed."""
    content_hash = sha256_of(path)
    if content_hash in manifest["files"]:
        return None

    match = FILENAME_RE.search(path.name)
    if match is None:
        raise ValueError(f"{path.name} has no YYYY-MM-DD date in its name")

    partition = f"dt={match.group(1)}"
    target_dir = config.ORDERS_LAKE_DIR / partition
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / path.name
    shutil.copy2(path, target)

    manifest["files"][content_hash] = {
        "source_name": path.name,
        "landed_path": str(target.relative_to(config.PROJECT_ROOT)),
        "bytes": path.stat().st_size,
        "landed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return target


def run() -> dict:
    manifest = read_manifest()
    files = discover()
    if not files:
        raise FileNotFoundError(
            f"No export files in {config.RAW_EXPORTS_DIR}. Run: python -m src.generate_sources"
        )

    landed: list[str] = []
    skipped = 0
    for path in files:
        target = land_file(path, manifest)
        if target is None:
            skipped += 1
        else:
            landed.append(target.relative_to(config.PROJECT_ROOT).as_posix())

    write_manifest(manifest)
    return {"files_seen": len(files), "files_landed": len(landed), "files_skipped": skipped}


def main() -> None:
    result = run()
    print(f"seen={result['files_seen']}  landed={result['files_landed']}  skipped={result['files_skipped']}")


if __name__ == "__main__":
    main()
