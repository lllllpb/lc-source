#!/usr/bin/env python3
"""Poll GitHub releases for every app in scripts/apps.json and refresh source.json.

downloadURL 直接用上游 GitHub Release 资产地址（仓库分发，无需任何自托管）。
"""
import json
import os
import re
import sys
import time
import urllib.request

MAX_VERSIONS = 5
HEARTBEAT_DAYS = 45
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "apps.json")
SOURCE = "source.json"
APP_FIELDS = ("name", "bundleIdentifier", "developerName", "subtitle",
              "localizedDescription", "iconURL", "tintColor")


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "lc-source-updater",
            **({"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]} if os.environ.get("GITHUB_TOKEN") else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pick_release(repo, asset_re):
    # /releases/latest skips prerelease=true; PiliPlus tags are often "-pre" builds
    for rel in api(f"/repos/{repo}/releases?per_page=30"):
        if rel.get("draft"):
            continue
        for a in rel.get("assets", []):
            if a.get("state", "uploaded") == "uploaded" and asset_re.search(a["name"]):
                return rel, a
    return None, None


def version_parts(asset, rel, asset_re):
    m = asset_re.search(asset["name"])
    gd = m.groupdict() if m else {}
    version = gd.get("version") or rel["tag_name"].lstrip("vV")
    build = gd.get("build") or version
    return version, build


def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    src = json.load(open(SOURCE, encoding="utf-8"))
    by_bundle = {a.get("bundleIdentifier"): a for a in src["apps"]}
    changed = False

    for m in manifest["apps"]:
        slug, repo = m["slug"], m["repo"]
        asset_re = re.compile(m.get("asset_regex") or r"\.ipa$")
        rel, asset = pick_release(repo, asset_re)
        if not rel:
            print(f"[{slug}] no release with a matching ipa asset ({repo})")
            continue
        version, build = version_parts(asset, rel, asset_re)
        new = {
            "version": version,
            "buildVersion": build,
            "buildNumber": build,
            "date": rel["published_at"],
            "localizedDescription": f"{rel['tag_name']} 未签名 IPA。",
            "downloadURL": asset["browser_download_url"],
            "size": asset["size"],
            "sha256": (asset.get("digest") or "").split(":", 1)[-1],
            "minOSVersion": m.get("minOSVersion", "15.0"),
        }

        app = by_bundle.get(m["bundleIdentifier"])
        if app is None:
            app = {k: m[k] for k in APP_FIELDS if k in m}
            app["screenshotURLs"] = []
            app["versions"] = []
            src["apps"].append(app)
            by_bundle[m["bundleIdentifier"]] = app

        for k in APP_FIELDS:  # 清单里改了卡片信息（iconURL/subtitle/...）也要同步进 source.json
            if k in m and app.get(k) != m[k]:
                app[k] = m[k]
                changed = True

        versions = app.get("versions", [])
        cur = versions[0] if versions else {}
        if (cur.get("version"), cur.get("buildNumber"), cur.get("downloadURL"),
                cur.get("size"), cur.get("sha256")) != (version, build, new["downloadURL"],
                                                         new["size"], new["sha256"]):
            kept = [v for v in versions if (v.get("version"), v.get("buildNumber")) != (version, build)][: MAX_VERSIONS - 1]
            app["versions"] = [new] + kept
            changed = True
            print(f"[{slug}] updated {rel['tag_name']} {version} ({build}) {asset['size']}")
        else:
            print(f"[{slug}] up to date {version} ({build})")

    known = {m["bundleIdentifier"] for m in manifest["apps"]}
    kept = [a for a in src["apps"] if a.get("bundleIdentifier") in known]
    if len(kept) != len(src["apps"]):
        print(f"pruned {len(src['apps']) - len(kept)} app(s) not in apps.json")
        src["apps"] = kept
        changed = True

    if changed:
        with open(SOURCE, "w", encoding="utf-8") as f:
            json.dump(src, f, ensure_ascii=False, indent=2)
            f.write("\n")
        return 0

    # no update: keep the scheduled workflow alive (GitHub disables it after 60 days without commits)
    hb = "heartbeat.txt"
    last = os.path.getmtime(hb) if os.path.exists(hb) else 0
    if time.time() - last > HEARTBEAT_DAYS * 86400:
        open(hb, "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        print("heartbeat touched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
