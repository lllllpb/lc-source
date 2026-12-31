#!/usr/bin/env python3
"""Poll PiliPlus releases and refresh source.json's PiliPlus entry."""
import json
import os
import re
import sys
import time
import urllib.request

REPO = "bggRGjQaUbCoE/PiliPlus"
ASSET_RE = re.compile(r"^PiliPlus_ios_(?P<version>[0-9.]+)\+(?P<build>[0-9]+)\.ipa$")
MAX_VERSIONS = 5
HEARTBEAT_DAYS = 45
# 国内直连下载：OpenList /d/ → 302 到 123 云盘 CDN（实测家宽 8.8MB/s、沙箱 10.8MB/s）。
# 文件由 NAS 侧 sync.py 每 30 分钟同步：/vol1/1000/www/ipa/pili.ipa → 123盘 /ipa/pili.ipa。
# 传输只有 302 那 650 字节走樱花 frp 隧道（10Mbps 上限不再卡大文件）。
# 备选：OpenList /p/（NAS 直出，1.36MB/s）、gh-proxy.com、自建 CF Worker lc-dl.
NAS_URL = "https://www.u2773125.nyat.app:49584/d/123%E7%9B%98/ipa/pili.ipa"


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


def pick_release():
    # /releases/latest skips prerelease=true; PiliPlus tags are often "-pre" builds
    for rel in api(f"/repos/{REPO}/releases?per_page=30"):
        if rel.get("draft"):
            continue
        if any(ASSET_RE.match(a["name"]) and a.get("state", "uploaded") == "uploaded" for a in rel["assets"]):
            return rel
    return None


def main():
    release = pick_release()
    if not release:
        print("no release with an uploaded ios ipa")
        return 1
    assets = [a for a in release["assets"] if ASSET_RE.match(a["name"])]
    if not assets:
        print("no matching ios ipa asset in release", release["tag_name"])
        return 1
    asset = assets[0]
    m = ASSET_RE.match(asset["name"])
    version, build = m["version"], m["build"]

    path = "source.json"
    src = json.load(open(path, encoding="utf-8"))
    app = next(a for a in src["apps"] if a["bundleIdentifier"] == "com.example.piliplus")
    versions = app.get("versions", [])
    new = {
        "version": version,
        "buildVersion": build,
        "buildNumber": build,
        "date": release["published_at"],
        "localizedDescription": f"{release['tag_name']} 未签名 IPA（CI --no-codesign 构建）。",
        "downloadURL": NAS_URL,
        "size": asset["size"],
        "sha256": (asset.get("digest") or "").split(":", 1)[-1],
        "minOSVersion": versions[0].get("minOSVersion", "15.0") if versions else "15.0",
    }

    changed = (not versions or versions[0].get("downloadURL") != new["downloadURL"]
               or (versions[0].get("version"), versions[0].get("buildNumber")) != (version, build))
    if changed:
        kept = [v for v in versions if (v.get("version"), v.get("buildNumber")) != (version, build)][: MAX_VERSIONS - 1]
        app["versions"] = [new] + kept
        with open(path, "w", encoding="utf-8") as f:
            json.dump(src, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("updated:", release["tag_name"], version, build, asset["size"])
        return 0

    # no update: keep the scheduled workflow alive (GitHub disables it after 60 days without commits)
    hb = "heartbeat.txt"
    last = os.path.getmtime(hb) if os.path.exists(hb) else 0
    if time.time() - last > HEARTBEAT_DAYS * 86400:
        open(hb, "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
        print("heartbeat touched")
    else:
        print("no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
