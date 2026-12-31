#!/usr/bin/env python3
"""把新的 App 加进 scripts/apps.json（自动从 GitHub Release 的 IPA 读 bundleId 等）。

用法：
  python3 scripts/add_app.py <owner/repo> --slug <slug> [--name ...] [--subtitle ...]
      [--description ...] [--icon-url https://...] [--tint-color #FB7299] [--asset-regex REGEX]

默认 asset_regex 自动从文件名推导（第一个数字段=version，第二个=build）；
文件名里没有版本号时用 release tag 兜底。加完 commit/push 即可，
Actions 会刷新 source.json。
"""
import argparse
import json
import os
import plistlib
import re
import sys
import tempfile
import urllib.request
import zipfile

import iconutil

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "apps.json")


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "lc-source-add-app",
            **({"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]} if os.environ.get("GITHUB_TOKEN") else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def guess_asset_regex(name):
    r"""PiliPlus_ios_2.2.2+5765.ipa -> ^PiliPlus_ios_(?P<version>[0-9.]+)\+(?P<build>[0-9]+)\.ipa$"""
    parts = re.split(r"(\d+(?:\.\d+)*)", name)
    out, seen = [], 0
    for p in parts:
        if not p:
            continue
        if re.fullmatch(r"\d+(?:\.\d+)*", p):
            if seen == 0:
                out.append("(?P<version>[0-9.]+)")
            elif seen == 1:
                out.append("(?P<build>[0-9.]+)")
            else:
                out.append(r"[0-9.]+")
            seen += 1
        else:
            out.append(re.escape(p))
    return "^" + "".join(out) + "$"


def read_ipa_plist(path):
    with zipfile.ZipFile(path) as z:
        info = next(n for n in z.namelist() if re.match(r"Payload/[^/]+\.app/Info\.plist$", n))
        return plistlib.loads(z.read(info))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="owner/repo")
    ap.add_argument("--slug", required=True, help="唯一键（文件名/清单键），如 bili")
    ap.add_argument("--name")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--icon-url", default="")
    ap.add_argument("--tint-color", default="#FB7299")
    ap.add_argument("--asset-regex")
    args = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", args.slug):
        sys.exit("slug 只能用小写字母、数字、- 和 _")

    rels = api(f"/repos/{args.repo}/releases?per_page=30")
    rx = re.compile(args.asset_regex) if args.asset_regex else re.compile(r"\.ipa$", re.I)
    rel = asset = None
    for r in rels:  # 最新 release 可能只有 mac/源码包，往下找第一个带匹配 ipa 的
        if r.get("draft"):
            continue
        asset = next((a for a in r.get("assets", []) if rx.search(a["name"])
                      and a.get("state", "uploaded") == "uploaded"), None)
        if asset:
            rel = r
            break
    if not rel:
        names = [a["name"] for r in rels for a in r.get("assets", [])][:10]
        sys.exit(f"没有匹配 {rx.pattern} 的 release 资产（最近资产: {names}）；只有 Actions artifact 的不行")
    if args.asset_regex is None:
        args.asset_regex = guess_asset_regex(asset["name"])

    icon = None
    with tempfile.TemporaryDirectory() as td:
        ipa = os.path.join(td, "app.ipa")
        urllib.request.urlretrieve(asset["browser_download_url"], ipa)
        pl = read_ipa_plist(ipa)
        try:
            icon = iconutil.icon_from_ipa(ipa)
        except Exception as e:  # noqa: BLE001
            print("icon from ipa failed:", e)
    if not icon:
        try:
            icon = iconutil.icon_from_repo(args.repo, os.environ.get("GITHUB_TOKEN"))
        except Exception as e:  # noqa: BLE001
            print("icon from repo failed:", e)
    bundle = pl["CFBundleIdentifier"]
    min_os = pl.get("MinimumOSVersion", "15.0")
    app_name = args.name or pl.get("CFBundleDisplayName") or pl.get("CFBundleName") or args.slug

    icon_url = args.icon_url
    if icon:
        icons_dir = os.path.join(os.path.dirname(HERE), "icons")
        os.makedirs(icons_dir, exist_ok=True)
        with open(os.path.join(icons_dir, args.slug + ".png"), "wb") as f:
            f.write(icon[1])
        print(f"icon: {icon[0]} -> icons/{args.slug}.png ({len(icon[1])} bytes)")
        if not icon_url:
            icon_url = f"https://lllllpb.github.io/lc-source/icons/{args.slug}.png"

    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    entry = {
        "slug": args.slug,
        "repo": args.repo,
        "asset_regex": args.asset_regex,
        "name": app_name,
        "bundleIdentifier": bundle,
        "developerName": args.repo.split("/")[0],
        "subtitle": args.subtitle,
        "localizedDescription": args.description,
        "iconURL": icon_url,
        "tintColor": args.tint_color,
        "minOSVersion": min_os,
    }
    manifest["apps"] = [a for a in manifest["apps"] if a["slug"] != args.slug] + [entry]
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(entry, ensure_ascii=False, indent=2))
    print(f"\n已写入 {MANIFEST}：commit+push 后 Actions 会刷新 source.json。")


if __name__ == "__main__":
    main()
