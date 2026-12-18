from pathlib import Path


def test_foundation_layout():
    required = {
        "web/src": "components pages layouts hooks services types store utils",
        "api": "routes models schemas services middleware config",
        "engines": "genomics audit population habitat",
        "data": "genomics population habitat references",
        "storage": "uploads results reports",
        ".": "worker shared reports tests scripts docs progress fixtures",
    }
    for base, names in required.items():
        for name in names.split():
            assert (Path(base) / name).is_dir(), f"Missing {base}/{name}"
    for file in (".env.example", ".gitignore", "compose.yaml", "requirements.txt",
                 "README.md", "SPRINT.md", "api/main.py", "web/package-lock.json"):
        assert Path(file).is_file(), file
    for name in "ARCHITECTURE API_CONTRACTS DATABASE_SCHEMA TEAM_GUIDE DATA_REQUIREMENTS TESTING".split():
        assert Path(f"docs/{name}.md").is_file(), name
