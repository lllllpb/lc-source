#!/usr/bin/env python3
"""纯标准库的 IPA 图标提取：处理 Apple 的 CgBI PNG (raw deflate + BGRA + 预乘 alpha)。

- pick_icon_from_ipa(ipa_path) -> (name, png_bytes) 或 None
- 若 IPA 里没有散落 AppIcon*.png，调用方可回退到仓库里的 AppIcon.appiconset。
"""
import re
import struct
import zipfile
import zlib

ICON_NAME_RE = re.compile(r"^Payload/[^/]+\.app/(?:AppIcon|Icon|Appicon)[^/]*\.png$", re.I)
_ANY_ICON_RE = re.compile(r"^Payload/[^/]+\.app/[^/]*[Ii]con[^/]*\.png$")


def _chunks(data):
    pos = 8
    while pos + 8 <= len(data):
        (ln,) = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        yield typ, data[pos + 8:pos + 8 + ln]
        pos += 12 + ln


def _unfilter(raw, w, h, bpp):
    stride = w * bpp
    out = bytearray()
    prev = bytearray(stride)
    pos = 0
    for _ in range(h):
        f = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out += line
        prev = line
    return out


def _chunk(typ, data):
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def _encode_png(w, h, rgba, alpha=True):
    bpp = 4 if alpha else 3
    rows = []
    for y in range(h):
        rows.append(b"\x00" + bytes(rgba[y * w * bpp:(y + 1) * w * bpp]))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + _chunk(b"IEND", b""))


def cgbi_to_png(data):
    """把 Apple CgBI PNG 转成标准 PNG；不是 CgBI 就原样返回。"""
    if b"CgBI" not in data[:200]:
        return data
    w = h = None
    idat = b""
    for typ, body in _chunks(data):
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype not in (2, 6):
                raise ValueError(f"unsupported CgBI IHDR depth={depth} type={ctype}")
        elif typ == b"IDAT":
            idat += body
    raw = zlib.decompressobj(-15).decompress(idat)
    bpp = 4
    px = _unfilter(raw, w, h, bpp)
    # CgBI: BGRA + premultiplied alpha -> RGBA
    for i in range(0, len(px), 4):
        b, g, r, a = px[i], px[i + 1], px[i + 2], px[i + 3]
        if 0 < a < 255:
            r = min(255, r * 255 // a)
            g = min(255, g * 255 // a)
            b = min(255, b * 255 // a)
        px[i], px[i + 1], px[i + 2], px[i + 3] = r, g, b, a
    return _encode_png(w, h, px)


def _size_hint(name):
    # AppIcon60x60@3x.png -> 180 ; AppIcon76x76@2x~ipad.png -> 152
    m = re.search(r"(\d+)x(\d+)", name)
    if not m:
        return 0
    scale = int(re.search(r"@(\d)x", name).group(1)) if re.search(r"@(\d)x", name) else 1
    return int(m.group(1)) * scale


def icon_from_ipa(ipa_path):
    """从 IPA 里挑最大的 AppIcon PNG，返回 (entry_name, standard_png_bytes) 或 None。"""
    with zipfile.ZipFile(ipa_path) as z:
        names = [n for n in z.namelist() if ICON_NAME_RE.match(n) or _ANY_ICON_RE.match(n)]
        if not names:
            return None
        names.sort(key=lambda n: (_size_hint(n), z.getinfo(n).file_size), reverse=True)
        for n in names:
            try:
                return n, cgbi_to_png(z.read(n))
            except Exception:  # noqa: BLE001
                continue
    return None


def icon_from_repo(repo, token=None):
    """从仓库里找 AppIcon / app_icon / logo 的 PNG（IPA 里没有散落图标时的兜底）。"""
    import json
    import urllib.parse
    import urllib.request

    def get(url, raw=False):
        req = urllib.request.Request(url, headers={
            "User-Agent": "lc-source-icon",
            **({"Authorization": "Bearer " + token} if token else {}),
        })
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read() if raw else json.load(r)

    info = get(f"https://api.github.com/repos/{repo}")
    branch = info.get("default_branch", "main")
    tree = get(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1").get("tree", [])
    cands = [t for t in tree if t.get("type") == "blob"
             and re.search(r"(appicon|app_icon|icon|logo)[^/]*\.png$", t["path"], re.I)]
    if not cands:
        return None

    def rank(t):
        path = t["path"].lower()
        grp = 0 if "appicon.appiconset" in path else (1 if "appicon" in path or "app_icon" in path else 2)
        return (grp, -(t.get("size") or 0))

    cands.sort(key=rank)
    t = cands[0]
    url = f"https://raw.githubusercontent.com/{repo}/{branch}/" + urllib.parse.quote(t["path"])
    return t["path"], get(url, raw=True)
