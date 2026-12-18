"""Optional offline preparation. Only fetch the reviewed MiniLM safetensors bundle."""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

from services.ai.retrieval import REVISION


def main():
    os.umask(0o077)
    root = Path(".local/minilm") / REVISION
    root.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path("services/ai/minilm.json").read_text())
    for name, expected in manifest.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                    raise ValueError(f"Unverified local file {name}")
            continue
        url = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/{name}"
        with (
            tempfile.NamedTemporaryFile(dir=path.parent) as output,
            urlopen(url, timeout=120) as response,
        ):
            hasher = hashlib.sha256()
            while data := response.read(1024 * 1024):
                if output.tell() + len(data) > 100_000_000:
                    raise ValueError(f"Oversize encoder file {name}")
                hasher.update(data)
                output.write(data)
            if hasher.hexdigest() != expected:
                raise ValueError(f"Encoder digest mismatch for {name}")
            output.flush()
            os.link(output.name, path)
    print(f"Verified {len(manifest)} files in {root}")


if __name__ == "__main__":
    main()
