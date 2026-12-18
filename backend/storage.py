from hashlib import sha256
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4


class DiskStorage:
    def __init__(self, root: Path):
        self.root = root

    def save(self, stream: BinaryIO, *, geopackage: bool = False) -> dict:
        self.root.mkdir(parents=True, exist_ok=True)
        key = uuid4().hex + (".gpkg" if geopackage else "")
        path = self.root / key
        digest = sha256()
        size = 0
        with path.open("xb") as output:
            try:
                while block := stream.read(1024 * 1024):
                    output.write(block)
                    digest.update(block)
                    size += len(block)
                output.flush()
            except BaseException:
                output.close()
                self.delete(key)
                raise
        return dict(path=key, sha256=digest.hexdigest(), size_bytes=size)

    def location(self, key: str) -> Path:
        token = key.removesuffix(".gpkg")
        if len(token) != 32 or any(c not in "0123456789abcdef" for c in token):
            raise ValueError("Invalid storage key")
        return self.root / key

    def delete(self, key: str):
        self.location(key).unlink(missing_ok=True)
