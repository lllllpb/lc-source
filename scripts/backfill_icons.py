#!/usr/bin/env python3
"""给 scripts/apps.json 里还没有图标的 App 补图标。

来源优先级：IPA 里的 AppIcon*.png（含 CgBI 解码）→ 仓库里的 AppIcon.appiconset / app_icon / logo。
图标写到 icons/<slug>.png，iconURL 填 GitHub Pages 地址。跑完由调用方再跑 update_source.py。
"""
import json
import os
import re
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import iconutil  # noqa: E402

MANIFEST = os.path.join(HERE, "apps.json")
ICONS = os.path.join(os.path.dirname(HERE), "icons")
ICON_BASE = "https://lllllpb.github.io/lc-source/icons/"
TOKEN = os.environ.get("GITHUB_TOKEN")


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "lc-backfill-icons",
                 **({"Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def latest_asset(repo, asset_re):
    for rel in api(f"/repos/{repo}/releases?per_page=30"):
        if rel.get("draft"):
            continue
        for a in rel.get("assets", []):
            if a.get("state", "uploaded") == "uploaded" and asset_re.search(a["name"]):
                return rel, a
    return None, None


def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    changed = False
    for m in manifest.get("apps", []):
        slug, repo = m["slug"], m["repo"]
        png = os.path.join(ICONS, slug + ".png")
        cur = m.get("iconURL") or ""
        cur_file = os.path.join(ICONS, cur.rsplit("/", 1)[-1]) if cur else ""
        if cur and cur_file and os.path.exists(cur_file):
            print(f"[{slug}] icon ok")
            continue
        icon = None
        try:
            rel, asset = latest_asset(repo, re.compile(m.get("asset_regex") or r"\.ipa$"))
            if asset:
                with tempfile.TemporaryDirectory() as td:
                    ipa = os.path.join(td, "app.ipa")
                    urllib.request.urlretrieve(asset["browser_download_url"], ipa)
                    icon = iconutil.icon_from_ipa(ipa)
                    print(f"[{slug}] ipa icon: {icon[0] if icon else None}")
        except Exception as e:  # noqa: BLE001
            print(f"[{slug}] ipa icon failed: {e}")
        if not icon:
            try:
                icon = iconutil.icon_from_repo(repo, TOKEN)
                print(f"[{slug}] repo icon: {icon[0] if icon else None}")
            except Exception as e:  # noqa: BLE001
                print(f"[{slug}] repo icon failed: {e}")
        if not icon:
            print(f"[{slug}] NO ICON")
            continue
        os.makedirs(ICONS, exist_ok=True)
        with open(png, "wb") as f:
            f.write(icon[1])
        m["iconURL"] = ICON_BASE + slug + ".png"
        changed = True
        print(f"[{slug}] wrote icons/{slug}.png ({len(icon[1])} bytes)")

    if changed:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print("changed" if changed else "nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
