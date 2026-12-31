#!/usr/bin/env python3
"""从「添加 App」issue 表单里解析 GitHub 仓库链接，自动把它写进 scripts/apps.json 并刷新 source.json。

输入（环境变量）：
  ISSUE_BODY   issue 正文（GitHub issue form 生成的 "### 字段" 结构）
  GITHUB_TOKEN 用于 GitHub API（Actions 自带）

输出：
  add-comment.md   回评到 issue 的 markdown
  GITHUB_OUTPUT: added=true|false  slug=...  close=true|false
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "apps.json")
SOURCE = os.path.join(os.path.dirname(HERE), "source.json")
COMMENT = "add-comment.md"


def emit(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


def clean(v):
    v = (v or "").strip()
    return "" if v in ("_No response_", "No response") else v


def parse_sections(body):
    sections, cur = {}, None
    for line in body.splitlines():
        m = re.match(r"^#{1,4}\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            sections.setdefault(cur, [])
            continue
        if cur is not None:
            sections[cur].append(line)
    return {k: clean("\n".join(v)) for k, v in sections.items()}


def section_of(sections, *keys):
    for k, v in sections.items():
        if any(w in k for w in keys):
            return v
    return ""


def write_comment(md):
    with open(COMMENT, "w", encoding="utf-8") as f:
        f.write(md.rstrip() + "\n")


def fail(msg, close=False):
    write_comment("❌ 没能添加：\n\n" + msg + "\n\n修好后再编辑这个 issue（或重开）即可重试；也可以直接告诉我。")
    emit("added", "false")
    emit("close", "true" if close else "false")
    print("FAIL:", msg)


def main():
    body = os.environ.get("ISSUE_BODY", "") or ""
    sections = parse_sections(body)

    link_text = section_of(sections, "仓库", "链接") or body
    m = re.search(r"github\.com[:/]+([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", link_text)
    if not m:
        fail("issue 里没找到 GitHub 仓库链接（要形如 `https://github.com/owner/repo`）")
        return
    owner, name = m.group(1), m.group(2)
    if name.endswith(".git"):
        name = name[:-4]
    repo = f"{owner}/{name}"

    slug_in = clean(section_of(sections, "短名"))
    note = clean(section_of(sections, "备注"))

    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    apps = manifest.get("apps", [])

    for a in apps:  # 已经收录过 -> 直接告知
        if a.get("repo", "").lower() == repo.lower():
            write_comment(
                f"ℹ️ `{repo}` 已经在源里了（{a.get('name')} · slug `{a.get('slug')}`），不用重复添加。\n\n"
                f"在 LiveContainer 的源页面刷新即可看到。"
            )
            emit("added", "false")
            emit("slug", a.get("slug", ""))
            emit("close", "true")
            print("exists:", a.get("slug"))
            return

    slug = slug_in.lower() if slug_in else re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "app"
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
        fail(f"短名 `{slug}` 不合法（只能用小写字母、数字、- 和 _）")
        return
    taken = {a.get("slug") for a in apps if a.get("repo", "").lower() != repo.lower()}
    base_slug, n = slug, 1
    while slug in taken:
        n += 1
        slug = f"{base_slug}-{n}"

    args = [sys.executable, os.path.join(HERE, "add_app.py"), repo, "--slug", slug]
    if note:
        args += ["--description", note]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout.strip())
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        fail(f"`{repo}` 拉取失败：\n\n```\n" + "\n".join(err)[-800:] + "\n```")
        return

    # 刷新 source.json，顺带把版本号写进回评
    env = dict(os.environ)
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "update_source.py")],
                        capture_output=True, text=True, env=env)
    # apps.json 里有 slug；source.json 里没有 slug 字段，用 bundleIdentifier 对应
    man2 = json.load(open(MANIFEST, encoding="utf-8"))
    entry = next((a for a in man2["apps"] if a.get("slug") == slug), {})
    app_name, bundle = entry.get("name", slug), entry.get("bundleIdentifier", "?")
    ver = ""
    try:
        src = json.load(open(SOURCE, encoding="utf-8"))
        app = next((a for a in src["apps"] if a.get("bundleIdentifier") == bundle), None)
        if app:
            v = app["versions"][0]
            ver = (f"- 版本：{v.get('version')}（build {v.get('buildNumber')}）\n"
                   f"- 下载：{v.get('downloadURL')}\n")
    except Exception:  # noqa: BLE001
        pass

    emit("added", "true")
    emit("slug", slug)
    emit("close", "true")
    write_comment(
        f"✅ 已加入源：**{app_name}**\n\n"
        f"- 仓库：`{repo}`\n- bundleId：`{bundle}`\n{ver}"
        f"- 短名：`{slug}`\n\n"
        f"源：https://lllllpb.github.io/lc-source/source.json —— 手机上 LiveContainer 源页面刷新即可看到。"
    )
    print("added", slug)
    if r2.returncode != 0:
        print("update_source rc=", r2.returncode, r2.stdout[-200:], r2.stderr[-200:])


if __name__ == "__main__":
    main()
