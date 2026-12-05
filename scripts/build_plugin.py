#!/usr/bin/env python3
"""Build a deterministic submission ZIP without publishing it."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "plugin-distribution"
OUTPUT = ROOT / "dist" / "ev-charging-restaurant-finder.zip"
GENERATED = {
    "assets/icon.png": ROOT / "assets" / "restaurant-ev-charging-icon.png",
    "skills/ev-dining/references/workflow.txt": ROOT / "chatgpt_instructions_short.txt",
}


def build(output: Path = OUTPUT) -> None:
    files = {path.relative_to(PACKAGE).as_posix(): path for path in PACKAGE.rglob("*") if path.is_file()}
    for name, path in GENERATED.items():
        if name in files:
            raise ValueError(f"Generated package path already exists: {name}")
        files[name] = path
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, path in sorted(files.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    build()
    print(OUTPUT)
