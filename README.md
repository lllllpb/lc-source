# lc-source

LiveContainer / AltStore 源（未签名 IPA）。列表见 `scripts/apps.json`。

## 添加源

- 源地址：`https://lllllpb.github.io/lc-source/source.json`
- LiveContainer：底部「Sources / 源」→ 右上 `+` → 粘贴上面地址。
- 深链：`livecontainer://source?url=https%3A%2F%2Flllllpb.github.io%2Flc-source%2Fsource.json`
- 备用（raw）：`https://raw.githubusercontent.com/lllllpb/lc-source/main/source.json`

## 已收录

| App | 版本 | 下载 |
|---|---|---|
| PiliPlus | 2.2.2 (5765) | `https://www.u2773125.nyat.app:49584/d/123%E7%9B%98/ipa/pili.ipa`（OpenList 302 → 123 云盘 CDN，实测家宽 8.8MB/s） |

## 加一个新的 App（三步）

前提：该 App 的 GitHub 仓库在 **Releases** 里发 `.ipa` 资产（只有 Actions artifact 不行）。

```bash
# 1. 加清单（自动下载 IPA 读 bundleId/minOS，自动推导 asset_regex）
python3 scripts/add_app.py <owner/repo> --slug <slug> --name <名字> \
    --subtitle "一句话简介" --description "详细说明" \
    --icon-url https://lllllpb.github.io/lc-source/icons/<slug>.png

# 2. 图标（可选）：把 PNG 放到 icons/<slug>.png
# 3. 提交
git add scripts/apps.json icons && git commit -m "add: <名字>" && git push
```

之后全自动：Actions（3 小时内，或手动 Run workflow）把新 App 写进 `source.json`；
NAS 的 `lc-source-sync`（每 30 分钟）下 IPA → 校验 sha256 → 落到 `/vol1/1000/www/ipa/<slug>.ipa` → 上传 123盘 `/ipa/<slug>.ipa`；
downloadURL 固定是 `https://www.u2773125.nyat.app:49584/d/123%E7%9B%98/ipa/<slug>.ipa`。
手机上 LiveContainer 源页面刷新即可看到。

`scripts/apps.json` 一条的结构：

| 字段 | 说明 |
|---|---|
| `slug` | 唯一键，也是文件名 `<slug>.ipa` |
| `repo` | GitHub `owner/repo` |
| `asset_regex` | 从 release 资产里挑 IPA 的正则；有 `(?P<version>)` / `(?P<build>)` 命名组时用它们做版本号，否则用 release tag |
| `name` / `bundleIdentifier` / `developerName` / `subtitle` / `localizedDescription` / `iconURL` / `tintColor` | 源卡片信息 |
| `minOSVersion` | 最低系统版本 |

## 更新

`source.json` 由 `scripts/update_source.py` 按 `scripts/apps.json` 自动生成（`versions[0]` 为最新版，LiveContainer 只装第一条）。

## 下载地址（国内直连）

- 主用（快）：`https://www.u2773125.nyat.app:49584/d/123%E7%9B%98/ipa/pili.ipa`
  —— 请求只 302 跳转到 123 云盘 CDN（同一个文件在 123盘 `/ipa/pili.ipa`），大文件不再走樱花 frp 的 10Mbit 隧道。
  实测：家宽（西安电信）8.8MB/s、沙箱 10.8MB/s，25MB 约 3 秒。
- 备用：`https://www.u2773125.nyat.app:49584/p/%E9%A3%9E%E7%89%9B/www/ipa/pili.ipa`
  —— 飞牛 NAS `/vol1/1000/www/ipa/pili.ipa` 经 OpenList `/p/` 代理直出（樱花 frp 限速 10Mbit，~1.3MB/s），不依赖网盘。
- 家里 Wi-Fi 还能用 LAN 直取（~280MB/s）：`http://192.168.1.145:8088/pili.ipa`
- 其他备选：`https://gh-proxy.com/` + GitHub Release 原地址（白天快、晚高峰被限速/超时）；CF Worker `https://lc-dl.lpb219.com/gh/...`；GitHub 原地址。
- 每个版本带 `sha256`（来自 GitHub API asset digest），可核对下载完整性：`shasum -a 256 文件.ipa`。

## NAS 同步

`/vol1/1000/docker/lc-source-sync/sync.py`（root crontab 每 30 分钟）：
读仓库 `scripts/apps.json` → 对每个 app 查 GitHub API → 有新版本就下载 → 校验 sha256（对 GitHub digest）→ 原子替换 `/vol1/1000/www/ipa/<slug>.ipa` → 通过 OpenList `PUT /api/fs/put` 覆盖 123盘 `/ipa/<slug>.ipa` → 写 `.lc-state.json` 并 Bark 推送。
因为 URL 固定，source.json 的 `downloadURL` 不用再变，只有 version/build/size/sha256 随 Actions 更新。

## 自动更新

`.github/workflows/update-source.yml` 每 3 小时（UTC 17 分）轮询 `scripts/apps.json` 里每个 repo 的最新 release，发现新的未签名 iOS IPA 就更新 `source.json` 的 `versions[0]` 并提交（无变化不提交；45 天无提交时写 `heartbeat.txt` 防 Actions schedule 被停用）。也可在 Actions 页手动 `Run workflow`。
