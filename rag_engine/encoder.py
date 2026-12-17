"""Only the model is shared. Neither queries nor document vectors are cached."""

from hashlib import sha256
from pathlib import Path
from threading import Lock
from urllib.request import urlopen
import os
import tempfile
import time

REPO = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
FILES = {
    "tokenizer.json": (
        "tokenizer.json",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
    "model.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    ),
}
_lock = Lock()
_session = None
_retry = 0


def weights(folder):
    folder.mkdir(exist_ok=True, parents=True)
    for name, (path, digest) in FILES.items():
        dest = folder / name
        if dest.exists() and sha256(dest.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(REPO + path, timeout=15) as res:
            data = res.read(25000000)
        if sha256(data).hexdigest() != digest:
            raise ValueError("Invalid model digest")
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(data)
        os.replace(f.name, dest)


def session():
    global _session, _retry
    with _lock:
        if (
            _session
            or time.monotonic() < _retry
            or os.getenv("WEB_ENCODER") == "lexical"
        ):
            return _session
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer

            folder = Path(__file__).resolve().parents[1] / "models"
            if not (folder / "model.onnx").exists():
                folder = Path(tempfile.gettempdir()) / "evidlens-v1"
            weights(folder)
            tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
            tokenizer.enable_padding()
            tokenizer.enable_truncation(max_length=192)
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 2
            opts.inter_op_num_threads = 1
            _session = (
                tokenizer,
                ort.InferenceSession(
                    str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"]
                ),
            )
        except Exception as e:
            print("Encoder unavailable", type(e).__name__)
            _retry = time.monotonic() + 60
        return _session


def embed(texts):
    import numpy as np

    model = session()
    if not model:
        return None
    tokenizer, net = model
    out = []
    for start in range(0, len(texts), 12):
        batch = tokenizer.encode_batch(texts[start : start + 12])
        tensors = {
            key: np.asarray([getattr(row, field) for row in batch], dtype=np.int64)
            for key, field in [
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            ]
        }
        hidden = net.run(None, tensors)[0]
        pooled = (hidden * tensors["attention_mask"][:, :, None]).sum(1)
        out.extend(
            pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
        )
    return np.asarray(out, dtype=np.float32)


if __name__ == "__main__":
    weights(Path("models"))
