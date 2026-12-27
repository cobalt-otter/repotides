"""Build a portable Python executable with documentation assets and license."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def build(target: Path) -> None:
    package = ROOT / "repotides"
    files = sorted(package.glob("*.py")) + sorted((package / "web").glob("*"))
    files.append(ROOT / "LICENSE")
    entry = b"from repotides.__main__ import main\nraise SystemExit(main())\n"
    payload = {"__main__.py": entry}
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"unexpected entry: {path.name}")
        if path.name != "LICENSE" and path.suffix not in (".py", ".js", ".css", ".html"):
            raise ValueError(f"unknown file type: {path.name}")
        payload[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "w") as archive:
        for name, content in sorted(payload.items()):
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    target = ROOT / "dist" / "repotides.pyz"
    build(target)
    print(f"Created {target.relative_to(ROOT)}")
