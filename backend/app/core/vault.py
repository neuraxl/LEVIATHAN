from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class ArtifactVault:
    """Local file-backed artifact vault for the single-node development phase."""

    def __init__(self, root: str | Path = "data/artifacts") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def store(self, name: str, content: str, author: str = "local-user") -> dict:
        artifact_id = str(uuid4())
        payload = content.encode("utf-8")
        digest = hashlib.sha256(payload).hexdigest()
        safe_name = Path(name).name[:120] or "artifact.txt"
        content_path = self.root / f"{artifact_id}-{safe_name}"
        metadata_path = self.root / f"{artifact_id}.json"
        content_path.write_bytes(payload)
        metadata = {
            "id": artifact_id,
            "name": safe_name,
            "author": author,
            "sha256": digest,
            "bytes": len(payload),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "content_file": content_path.name,
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata

    def verify(self, artifact_id: str) -> dict:
        metadata_path = self.root / f"{artifact_id}.json"
        if not metadata_path.exists():
            raise FileNotFoundError(artifact_id)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        content_path = self.root / metadata["content_file"]
        if not content_path.exists():
            return {"id": artifact_id, "valid": False, "reason": "content_missing"}
        actual = hashlib.sha256(content_path.read_bytes()).hexdigest()
        return {
            "id": artifact_id,
            "valid": actual == metadata["sha256"],
            "expected_sha256": metadata["sha256"],
            "actual_sha256": actual,
        }
