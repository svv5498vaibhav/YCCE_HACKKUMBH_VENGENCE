from hashlib import sha256
from pathlib import Path, PureWindowsPath


def private_path(root: Path, key: str) -> Path:
    parts = key.split("/")
    if (not key or not key.isprintable() or PureWindowsPath(key).anchor or "\\" in key or ":" in key
            or any(part in {"", ".", ".."} or part.endswith((" ", ".")) for part in parts)):
        raise ValueError("Unsafe file key")
    path = root.joinpath(*parts)
    if not path.resolve().is_relative_to(root.resolve()) or path.resolve() != path:
        raise ValueError("Path outside private storage or symbolic link")
    return path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(256 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()
