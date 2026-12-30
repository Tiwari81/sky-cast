"""Generate Netlify's static frontend from the Flask template."""
import os
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "netlify-dist"


def main():
    origin = os.environ.get("SKYCAST_API_ORIGIN", "").strip().rstrip("/")
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
            parsed.password or parsed.path or parsed.query or parsed.fragment or
            any(c.isspace() for c in origin)):
        raise SystemExit("Set SKYCAST_API_ORIGIN to the HTTPS origin of your deployed Flask backend.")
    # Copy only public assets. Keep Python code, credentials and database files private.
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "public", DIST)
    template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")

    def static_url(match):
        relative = match.group(1)
        if not (DIST / "static" / relative).is_file():
            raise SystemExit(f"Missing frontend asset: {relative}")
        return "/static/" + relative

    html = re.sub(r"\{\{\s*url_for\('static',\s*filename='([^']+)'\)\s*\}\}", static_url, template)
    if "{{" in html or "{%" in html:
        raise SystemExit("Unresolved Flask template expressions.")
    (DIST / "index.html").write_text(html, encoding="utf-8")
    (DIST / "_redirects").write_text(
        f"/api/*  {origin}/api/:splat  200!\n", encoding="utf-8"
    )
    print("SkyCast frontend and API proxy configuration built.")


if __name__ == "__main__":
    main()
