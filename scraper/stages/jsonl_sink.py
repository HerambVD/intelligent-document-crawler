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

from scraper.core.schema import AIDocument

logger = logging.getLogger(__name__)


class JsonlSink:
    """Writes documents to a newline-delimited JSON file, idempotently.

    A manifest file (``<output>.manifest.json``) records each document's
    content hash. On open, the sink loads any existing collection so that a
    re-run *reconciles* it: unchanged documents are preserved, changed ones are
    overwritten in place, and new ones are added — never duplicated.

    Deduplication is twofold:
      * by ``id`` (canonical URL) — re-fetching the same URL doesn't duplicate;
      * by ``content_hash`` — two different URLs serving identical content (e.g.
        ``/`` and ``/index.html``) collapse to a single document, with the
        first-seen URL kept.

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
        # Reverse index content_hash -> id, to detect same-content/different-URL
        # duplicates and keep only the first occurrence.
        self._hash_to_id: dict[str, str] = {
            rec["content_hash"]: doc_id
            for doc_id, rec in self._buffer.items()
            if "content_hash" in rec
        }

    def write(self, document: AIDocument) -> bool:
        """Buffer a document for output unless it duplicates an existing one.

        Skips a document when its URL was already written with the same content
        (no change), or when its content is identical to a *different* URL
        already in the collection (same-content duplicate).

        Returns:
            True if the document is new or changed (will be written), False if
            it's a duplicate that was skipped.
        """
        previous_hash = self._seen.get(document.id)
        if previous_hash == document.content_hash:
            logger.debug("skipping unchanged document %s", document.url)
            return False

        existing_id = self._hash_to_id.get(document.content_hash)
        if existing_id is not None and existing_id != document.id:
            logger.info(
                "skipping duplicate content at %s (same as already-collected %s)",
                document.url, self._buffer[existing_id].get("url"),
            )
            return False

        self._buffer[document.id] = document.to_dict()
        self._seen[document.id] = document.content_hash
        self._hash_to_id[document.content_hash] = document.id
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
