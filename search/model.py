"""Turns text into vectors with a small open model that runs on an ordinary CPU.

The model is all-MiniLM-L6-v2 (Apache 2.0 licence) in ONNX format, as published
by the Chroma project. It is downloaded once (83 MB), checked against its
published checksum and kept in the user's cache folder.
"""

import hashlib
import os
import tarfile
from pathlib import Path

import numpy as np
import onnxruntime
import requests
from tokenizers import Tokenizer

MODEL_URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
MODEL_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
CACHE = Path(os.environ.get("OUTBREAKROOTS_CACHE", Path.home() / ".cache" / "outbreakroots"))
DIMENSIONS = 384
MAX_TOKENS = 256
BATCH = 64


def model_folder():
    """Download the model if needed and return the folder that holds it."""
    folder = CACHE / f"minilm-{MODEL_SHA256[:12]}"
    files = [folder / name for name in ("model.onnx", "tokenizer.json")]
    if all(path.exists() for path in files):
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "download.tar.gz"
    digest = hashlib.sha256()
    with requests.get(MODEL_URL, timeout=60, stream=True) as response, archive.open("wb") as file:
        response.raise_for_status()
        for chunk in response.iter_content(1 << 20):
            digest.update(chunk)
            file.write(chunk)
    if digest.hexdigest() != MODEL_SHA256:
        archive.unlink()
        raise RuntimeError("The downloaded model does not match its published checksum.")
    with tarfile.open(archive) as tar:
        for path in files:
            partial = path.with_suffix(".part")
            partial.write_bytes(tar.extractfile(f"onnx/{path.name}").read())
            partial.replace(path)
    archive.unlink()
    return folder


class Embedder:
    def __init__(self):
        folder = model_folder()
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.tokenizer.enable_padding()
        self.session = onnxruntime.InferenceSession(
            str(folder / "model.onnx"), providers=["CPUExecutionProvider"]
        )

    def __call__(self, texts):
        """Return one vector of length 1 per text."""
        vectors = np.zeros((len(texts), DIMENSIONS), dtype=np.float32)
        by_length = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # Less padding.
        for start in range(0, len(texts), BATCH):
            batch = by_length[start:start + BATCH]
            encoded = self.tokenizer.encode_batch([texts[i] for i in batch])
            ids = np.array([e.ids for e in encoded], dtype=np.int64)
            mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            tokens = self.session.run(None, {
                "input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids),
            })[0]
            mean = (tokens * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            vectors[batch] = mean / np.linalg.norm(mean, axis=1, keepdims=True)
        return vectors
