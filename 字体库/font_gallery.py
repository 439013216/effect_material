from __future__ import annotations

import argparse
import json
import mimetypes
import re
from dataclasses import dataclass
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote

try:
    from fontTools.ttLib import TTCollection, TTFont
except Exception:  # pragma: no cover - 仅用于缺少本机依赖时降级
    TTCollection = None
    TTFont = None


ROOT = Path(__file__).resolve().parent
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2"}
SKIP_DIRS = {"licenses", "__pycache__"}
SAMPLE_TEXT = "中文标题 字体预览 0123456789 ABC xyz"


@dataclass(frozen=True)
class FontName:
    family: str
    style: str


def normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def load_sources() -> dict[str, dict]:
    path = ROOT / "font_sources.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {entry["file"]: entry for entry in data.get("sources", [])}


def font_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in FONT_EXTENSIONS:
            continue
        if any(part in SKIP_DIRS or part.startswith(".") for part in path.relative_to(ROOT).parts):
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.name.lower())


def best_name_record(font) -> FontName | None:
    names = font["name"].names

    def pick(name_id: int) -> str | None:
        preferred = []
        fallback = []
        for record in names:
            if record.nameID != name_id:
                continue
            try:
                text = record.toUnicode().strip()
            except Exception:
                continue
            if not text:
                continue
            if record.langID in {0x409, 0x804, 0x4}:
                preferred.append(text)
            fallback.append(text)
        return (preferred or fallback or [None])[0]

    family = pick(1) or pick(16)
    style = pick(2) or pick(17) or "Regular"
    if not family:
        return None
    return FontName(family=family, style=style)


def read_font_name(path: Path) -> FontName:
    if TTFont is None:
        return FontName(family=path.stem, style="")
    try:
        if path.suffix.lower() in {".ttc", ".otc"} and TTCollection is not None:
            collection = TTCollection(path)
            first = collection.fonts[0]
            return best_name_record(first) or FontName(family=path.stem, style="")
        font = TTFont(path, lazy=True, recalcBBoxes=False, recalcTimestamp=False)
        return best_name_record(font) or FontName(family=path.stem, style="")
    except Exception:
        return FontName(family=path.stem, style="")


def find_license(path: Path, source: dict | None) -> tuple[str, str, str]:
    if source:
        license_file = source.get("license_file", "")
        license_path = ROOT / license_file if license_file else None
        if license_path and license_path.exists():
            return "verified", source.get("license", ""), license_file.replace("\\", "/")
        return "missing", source.get("license", ""), license_file.replace("\\", "/")

    key = normalize_key(path.stem)
    for license_path in sorted((ROOT / "licenses").glob("*")):
        license_key = normalize_key(license_path.stem)
        if key and (key in license_key or license_key in key):
            return "matched", "license file found by filename", license_path.relative_to(ROOT).as_posix()
    return "missing", "", ""


def build_payload() -> dict:
    sources = load_sources()
    fonts = []
    for index, path in enumerate(font_files()):
        rel = path.relative_to(ROOT).as_posix()
        source = sources.get(rel) or sources.get(path.name)
        name = read_font_name(path)
        status, license_name, license_file = find_license(path, source)
        fonts.append(
            {
                "id": f"font_{index}",
                "file": rel,
                "family": source.get("family") if source else name.family,
                "internal_family": name.family,
                "style": name.style,
                "size": path.stat().st_size,
                "license_status": status,
                "license": license_name,
                "license_file": license_file,
                "source_url": source.get("source_url", "") if source else "",
                "sample": SAMPLE_TEXT,
                "web_safe": path.suffix.lower() not in {".ttc", ".otc"},
            }
        )
    return {"root": str(ROOT), "count": len(fonts), "fonts": fonts}


class FontGalleryHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self) -> None:
        clean_path = unquote(self.path.split("?", 1)[0])
        if clean_path == "/api/fonts":
            payload = json.dumps(build_payload(), ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if clean_path.startswith("/font/"):
            rel = clean_path[len("/font/") :]
            path = (ROOT / rel).resolve()
            if ROOT not in path.parents or not path.exists() or path.suffix.lower() not in FONT_EXTENSIONS:
                self.send_error(404)
                return
            mime_type = mimetypes.guess_type(path.name)[0] or "font/ttf"
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the local free-commercial font gallery.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8765, type=int)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), FontGalleryHandler)
    print(f"Font gallery: http://{args.host}:{args.port}/index.html")
    print(f"Font root: {ROOT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
