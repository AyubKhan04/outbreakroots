"""Build and load the vector index of outbreak comments.

    python -m search.index

Each sentence gets its own vector, because the cause is usually one sentence in a
long comment. Sentences that appear in almost every report, such as "District RRT
investigated the outbreak", are left out.

The vectors are saved in one small file per year, so a weekly update changes only
the current year. Only sentences that are not in the index yet are processed.
"""

import hashlib
import re
from dataclasses import dataclass

import numpy as np

from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows
from search.model import DIMENSIONS, Embedder

VECTOR_DIR = DATA / "vectors"
SCALE = 254  # Vectors are saved as whole numbers from -127 to 127.
ROUTINE = re.compile(
    r"^(?:district |block |state )?RRT |community awareness|health education|treated symptomatically"
    r"|^cases (?:were )?treated|diagnosed clinically|no deaths? reported",
    re.IGNORECASE,
)


def sentences(comment):
    """Split a comment, leaving out routine sentences unless nothing else is there."""
    parts = [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z0-9])", comment) if s.strip()]
    return [s for s in parts if not ROUTINE.search(s)] or parts


def key(sentence):
    return hashlib.sha256(sentence.encode()).hexdigest()[:16]


def outbreaks_to_index(path=OUTBREAKS_PATH):
    return [row for row in read_rows(path) if row["follow_up"] == "False"]


def load_vectors(folder=VECTOR_DIR):
    vectors = {}
    for path in sorted(folder.glob("*.npz")):
        with np.load(path, allow_pickle=False) as saved:
            vectors.update(zip(saved["keys"].tolist(), saved["vectors"]))
    return vectors


def build(rows, folder=VECTOR_DIR, embed=None):
    """Update the saved vectors to match the rows. Return how many were new."""
    known = load_vectors(folder)
    texts = {key(s): s for row in rows for s in sentences(row["comment"])}
    missing = sorted(texts.keys() - known.keys())
    if missing:
        embed = embed or Embedder()
        fresh = embed([texts[k] for k in missing])
        known.update(zip(missing, np.clip(np.rint(fresh * SCALE), -127, 127).astype(np.int8)))
    folder.mkdir(parents=True, exist_ok=True)
    saved = set()  # Each sentence is stored once, in the first year that used it.
    years = sorted({row["report_year"] for row in rows})
    for year in years:
        used = {key(s) for row in rows if row["report_year"] == year for s in sentences(row["comment"])}
        keys = sorted(used - saved)
        saved.update(keys)
        path = folder / f"{year}.npz"
        if path.exists():
            with np.load(path, allow_pickle=False) as old:
                if old["keys"].tolist() == keys:
                    continue
        vectors = np.array([known[k] for k in keys], dtype=np.int8).reshape(-1, DIMENSIONS)
        np.savez_compressed(path, keys=np.array(keys), vectors=vectors)
    for path in folder.glob("*.npz"):
        if path.stem not in years:
            path.unlink()
    return len(missing)


@dataclass
class Index:
    rows: list
    vectors: np.ndarray  # One per sentence.
    owner: np.ndarray  # Which row each sentence belongs to.
    texts: list

    @classmethod
    def load(cls, rows=None, folder=VECTOR_DIR):
        rows = outbreaks_to_index() if rows is None else rows
        known = load_vectors(folder)
        pairs = [(i, s) for i, row in enumerate(rows) for s in sentences(row["comment"])]
        try:
            vectors = np.array([known[key(s)] for _, s in pairs], dtype=np.float32) / SCALE
        except KeyError:
            raise RuntimeError("The index is out of date. Run: python -m search.index") from None
        return cls(rows, vectors, np.array([i for i, _ in pairs]), [s for _, s in pairs])

    def outbreak_vectors(self):
        """One vector per outbreak: the average of its sentences."""
        total = np.zeros((len(self.rows), self.vectors.shape[1]), dtype=np.float32)
        np.add.at(total, self.owner, self.vectors)
        return total / np.linalg.norm(total, axis=1, keepdims=True)


if __name__ == "__main__":
    print(f"Added {build(outbreaks_to_index())} new sentences to the index")
