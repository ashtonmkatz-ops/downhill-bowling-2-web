#!/usr/bin/env python3
import base64
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "Build"
TEMPLATE = ROOT / "TemplateData"
OUTPUT = ROOT / "downhill-bowling-single.html"


def data_url(path):
    suffix = path.suffix.lower()
    media_type = {
        ".ico": "image/x-icon",
        ".png": "image/png",
    }.get(suffix, "application/octet-stream")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_type};base64,{encoded}"


def main():
    loader = (BUILD / "UnityLoader.js").read_text(encoding="utf-8")
    old_resolver = r"return e.match(/(http|https|ftp|file):\/\//)?e:"
    new_resolver = r"return /^(?:https?|ftp|file|blob):/.test(e)?e:"
    if loader.count(old_resolver) != 1:
        raise RuntimeError("Could not locate UnityLoader's build URL resolver")
    loader = loader.replace(old_resolver, new_resolver, 1)

    styles = (TEMPLATE / "style.css").read_text(encoding="utf-8")
    styles = re.sub(
        r"url\(['\"]?([^'\")]+)['\"]?\)",
        lambda match: f"url('{data_url(TEMPLATE / match.group(1))}')",
        styles,
    )
    progress = (TEMPLATE / "UnityProgress.js").read_text(encoding="utf-8")

    config = json.loads((BUILD / "webport.json").read_text(encoding="utf-8"))
    embedded_files = {}
    for key in ("dataUrl", "asmCodeUrl", "asmMemoryUrl", "asmFrameworkUrl"):
        asset = BUILD / config[key]
        embedded_files[config[key]] = base64.b64encode(asset.read_bytes()).decode("ascii")

    favicon = data_url(TEMPLATE / "favicon.ico")
    page = f"""<!DOCTYPE html>
<html lang="en-us">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Downhill Bowling</title>
  <link rel="icon" href="{favicon}">
  <style>
{styles}
    html, body {{ width: 100%; height: 100%; margin: 0; overflow: hidden; background: #000; }}
    #gameContainer {{ width: min(960px, 100vw); height: min(600px, 100vh); }}
    @media (max-aspect-ratio: 8/5) {{
      #gameContainer {{ width: 100vw; height: min(62.5vw, 100vh); }}
    }}
  </style>
  <script>{progress}</script>
  <script>{loader}</script>
</head>
<body>
  <div class="webgl-content">
    <div id="gameContainer"></div>
    <div class="footer">
      <div class="webgl-logo"></div>
      <div class="fullscreen" onclick="gameInstance.SetFullscreen(1)"></div>
      <div class="title">Downhill Bowling</div>
    </div>
  </div>
  <script id="embedded-build" type="application/json">{json.dumps(embedded_files, separators=(",", ":"))}</script>
  <script>
    const embedded = document.getElementById("embedded-build");
    const files = JSON.parse(embedded.textContent);
    embedded.remove();
    const urls = {{}};
    for (const [name, encoded] of Object.entries(files)) {{
      const binary = atob(encoded);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      urls[name] = URL.createObjectURL(new Blob([bytes]));
    }}
    const build = {json.dumps(config, separators=(",", ":"))};
    for (const key of ["dataUrl", "asmCodeUrl", "asmMemoryUrl", "asmFrameworkUrl"]) {{
      build[key] = urls[build[key]];
    }}
    const configUrl = URL.createObjectURL(
      new Blob([JSON.stringify(build)], {{ type: "application/json" }})
    );
    var gameInstance = UnityLoader.instantiate(
      "gameContainer",
      configUrl,
      {{ onProgress: UnityProgress }}
    );
  </script>
</body>
</html>
"""
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
