# lc-source

LiveContainer / AltStore 源（未签名 IPA）。当前收录：**PiliPlus**。

## 添加源

- 源地址：`https://lllllpb.github.io/lc-source/source.json`
- LiveContainer：底部「Sources / 源」→ 右上 `+` → 粘贴上面地址。
- 深链：`livecontainer://source?url=https%3A%2F%2Flllllpb.github.io%2Flc-source%2Fsource.json`
- 备用（raw）：`https://raw.githubusercontent.com/lllllpb/lc-source/main/source.json`

## 已收录

| App | 版本 | 下载 |
|---|---|---|
| PiliPlus | 2.2.2 (5765) | `https://lc-dl.lpb219.com/gh/...`（自建 Cloudflare Worker 反代 GitHub Release，国内可直连，无需代理） |

## 更新

改 `source.json` 里 `versions[0]` 的 `version` / `buildVersion` / `buildNumber` / `date` / `downloadURL` / `size` 即可（`versions[0]` 为最新版，LiveContainer 只装第一条）。

## 下载加速（lc-dl Worker）

- `downloadURL` 走 `https://lc-dl.lpb219.com/gh/<owner>/<repo>/releases/download/<tag>/<file>`，
  由 Cloudflare Worker `lc-dl` 反代 GitHub Release（白名单仅 bggRGjQaUbCoE/PiliPlus），支持 Range / HEAD / 302 跟随。
- 直连 GitHub 地址仍然可用，把前缀 `https://lc-dl.lpb219.com/gh/` 去掉即可。
- 每个版本带 `sha256`（来自 GitHub API asset digest），可核对下载完整性。

## 自动更新

`.github/workflows/update-source.yml` 每 3 小时（UTC 17 分）轮询 PiliPlus 最新 release，发现新的未签名 iOS IPA 就更新 `source.json` 的 `versions[0]` 并提交（无变化不提交；45 天无提交时写 `heartbeat.txt` 防 Actions schedule 被停用）。也可在 Actions 页手动 `Run workflow`。
