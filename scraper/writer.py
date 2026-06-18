"""Output sinks and idempotent JSONL writing.

The writer is hidden behind a small :class:`DocumentSink` interface so the rest
of the pipeline doesn't care *where* documents go. Today that's a local JSONL
file; in production the same seam could front S3, a database, or a vector
store — see the README's "Future Work".

Idempotency is handled here: a sidecar manifest maps document id -> content
hash. On a re-run we skip documents whose content is unchanged and overwrite
the output cleanly, so running twice never produces "crazy duplicates".
"""

from __future__ import annotations

import json
import logging
import os
from typing import Protocol

from scraper.schema import AIDocument

logger = logging.getLogger(__name__)


class DocumentSink(Protocol):
    """A destination for AI documents."""

    def write(self, document: AIDocument) -> bool:
        """Persist a document. Returns True if newly written, False if skipped."""
        ...

    def close(self) -> None:
        """Flush and release any resources."""
        ...


class JsonlSink:
    """Writes documents to a newline-delimited JSON file, idempotently.

    A manifest file (``<output>.manifest.json``) records each document's
    content hash. On open, the sink loads any existing collection so that a
    re-run *reconciles* it: unchanged documents are preserved, changed ones are
    overwritten in place, and new ones are added — never duplicated.

    Args:
        path: Output ``.jsonl`` file path.
    """

    def __init__(self, path: str) -> None:
        self.path = path
        self.manifest_path = f"{path}.manifest.json"
        # id -> content_hash for everything already persisted (from prior runs).
        self._seen: dict[str, str] = self._load_manifest()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        # Buffer of documents to persist on close, keyed by id. Pre-seeded with
        # the existing collection so a re-run that skips unchanged pages doesn't
        # drop them from the output file.
        self._buffer: dict[str, dict] = self._load_existing()

    def write(self, document: AIDocument) -> bool:
        """Buffer a document for output unless it's an unchanged duplicate.

        Returns:
            True if the document is new or changed (will be written), False if
            it's identical to a previously seen version (skipped).
        """
        previous_hash = self._seen.get(document.id)
        if previous_hash == document.content_hash:
            logger.debug("skipping unchanged document %s", document.url)
            return False

        self._buffer[document.id] = document.to_dict()
        self._seen[document.id] = document.content_hash
        return True

    def close(self) -> None:
        """Write all buffered documents to disk and persist the manifest."""
        with open(self.path, "w", encoding="utf-8") as fh:
            for record in self._buffer.values():
                fh.write(json.dumps(record, ensure_ascii=False))
                fh.write("\n")

        with open(self.manifest_path, "w", encoding="utf-8") as fh:
            json.dump(self._seen, fh)

        logger.info("wrote %d documents to %s", len(self._buffer), self.path)

    def _load_existing(self) -> dict[str, dict]:
        """Load the existing JSONL collection into an id-keyed buffer."""
        if not os.path.exists(self.path):
            return {}
        records: dict[str, dict] = {}
        try:
            with open(self.path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    record = json.loads(line)
                    records[record["id"]] = record
        except (json.JSONDecodeError, OSError, KeyError) as exc:
            logger.warning("could not read existing output %s: %s", self.path, exc)
            return {}
        return records

    def _load_manifest(self) -> dict[str, str]:
        """Load the id -> content-hash manifest from a previous run, if any."""
        if not os.path.exists(self.manifest_path):
            return {}
        try:
            with open(self.manifest_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("could not read manifest %s: %s", self.manifest_path, exc)
            return {}