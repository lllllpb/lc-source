# lc-source

LiveContainer / AltStore 源（未签名 IPA）。列表见 `scripts/apps.json`。

## 添加源

- 源地址：`https://lllllpb.github.io/lc-source/source.json`
- LiveContainer：底部「Sources / 源」→ 右上 `+` → 粘贴上面地址。
- 深链：`livecontainer://source?url=https%3A%2F%2Flllllpb.github.io%2Flc-source%2Fsource.json`
- 备用（raw）：`https://raw.githubusercontent.com/lllllpb/lc-source/main/source.json`

## 已收录

| App | 版本 | 说明 |
|---|---|---|
| PiliPlus | 2.2.2 (5765) | 哔哩哔哩第三方客户端 |
| LiLite | 1.0.80 (1.0.80) | 另一个 B 站第三方客户端 |
| BiliSail | 1.3.5 (0) | BiliSail：B 站第三方客户端 |
| 有个果 | 0.2.3 (4) | 红果短剧 iOS 客户端 |
| 哔哩哔哩（去广告） | 8.89.0 (3.2.0) | BiliBiliMApp：官方客户端逆向去广告版 |
| cilicili | 2.3.2 (2.3.2) | cilicili：B 站第三方客户端 |

下载地址均为上游 GitHub Release 资产直链（见 `source.json`）。

## 加一个新的 App

**方式 0（飞牛提交页）**

<https://lc.lpb219.com/> —— 打开后贴 `https://github.com/owner/repo` → 点「提交」，
飞牛上的小服务（`lc-submit`）代你建带 `add-app` 标签的 issue，页面会显示 Actions 的返回结果（几十秒）。
页面需要访问 key（`?k=...`，私聊我给）。

**资源管理（同一页面「资源管理」标签页，`https://lc.lpb219.com/?k=<key>#manage`）**

列出 `scripts/apps.json` 里的全部 App，逐个可改：名称、副标题（备注）、描述、主题色、换图标（上传图片，自动压到 ≤512px 存 `icons/<slug>.png`）、删除（同时删 `icons/` 里只被它引用的图标）。保存/删除后直接 commit 到仓库并触发 update-source，20–60 秒 `source.json` 刷新。

**方式 1（GitHub issue 表单，任何人可用）**

打开 <https://github.com/lllllpb/lc-source/issues/new?template=add-app.yml> → 在「仓库链接」里粘贴
`https://github.com/owner/repo` → 点 `Submit new issue`。

几秒后 Actions 自动：解析链接 → 拉最新 Release 的 `.ipa` → 读 Info.plist 填 bundleId/最低系统 →
写进 `scripts/apps.json` → 刷新 `source.json` → 在 issue 里回评结果并关闭 issue。
手机上 LiveContainer 源页面刷新即可看到。短名、显示名、简介都可留空（自动取）。
失败会保留 issue 并回评原因；改好链接后编辑 issue（或重开）会重跑。

**方式 A（Actions 表单）**

打开 <https://github.com/lllllpb/lc-source/actions/workflows/add-app.yml> → `Run workflow` → 填表：

| 输入 | 说明 |
|---|---|
| `repo` | GitHub 仓库 `owner/repo`（必须往 **Releases** 发未签名 `.ipa`） |
| `slug` | 唯一键，小写字母/数字/连字符，如 `bilisail` |
| 其余 | 显示名、简介、图标 URL、主题色、`asset_regex` 都能留空（自动填） |

点绿色按钮后 1 分钟，这个 App 就出现在 `source.json`；手机上 LiveContainer 源页面刷新即可。

**方式 B（一句话）**：把 `<owner/repo>` 发给我，我用 `gh workflow run add-app.yml -f repo=... -f slug=...` 代跑。

**方式 C（本地脚本）**

```bash
python3 scripts/add_app.py <owner/repo> --slug <slug> --name <名字> \
    --subtitle "一句话简介" --description "详细说明" \
    --icon-url https://lllllpb.github.io/lc-source/icons/<slug>.png
git add scripts/apps.json && git commit -m "add: <名字>" && git push
```

图标可选：放到 `icons/<slug>.png` 并把 `iconURL` 填 `https://lllllpb.github.io/lc-source/icons/<slug>.png`。

前提：该 App 的 GitHub 仓库在 **Releases** 里发 `.ipa` 资产（只有 Actions artifact 不行），且是未签名 IPA（LiveContainer 自己签）。

`scripts/apps.json` 一条的结构：

| 字段 | 说明 |
|---|---|
| `slug` | 唯一键（清单里标识这个 app） |
| `repo` | GitHub `owner/repo` |
| `asset_regex` | 从 release 资产里挑 IPA 的正则；有 `(?P<version>)` / `(?P<build>)` 命名组时用它们做版本号，否则用 release tag |
| `name` / `bundleIdentifier` / `developerName` / `subtitle` / `localizedDescription` / `iconURL` / `tintColor` | 源卡片信息 |
| `minOSVersion` | 最低系统版本 |

## 更新

`source.json` 由 `scripts/update_source.py` 按 `scripts/apps.json` 自动生成（`versions[0]` 为最新版，LiveContainer 只装第一条）。

## 下载地址

- downloadURL 直接用上游 GitHub Release 资产地址，例：
  `https://github.com/bggRGjQaUbCoE/PiliPlus/releases/download/2.2.2-pre3/PiliPlus_ios_2.2.2%2B5765.ipa`
  不需要自托管或定时同步。
- 国内直连 GitHub 慢时可手动加速（任选其一，把原地址粘在后面）：
  - `https://gh-proxy.com/` + 原地址
  - `https://lc-dl.lpb219.com/gh/<owner>/<repo>/releases/download/<tag>/<file>`（自建 CF Worker）
- 每个版本带 `sha256`（来自 GitHub API asset digest），可核对下载完整性：`shasum -a 256 文件.ipa`。

## 自动更新

`.github/workflows/update-source.yml` 每 3 小时（UTC 17 分）轮询 `scripts/apps.json` 里每个 repo 的最新 release，发现新的未签名 iOS IPA 就更新 `source.json` 的 `versions[0]` 并提交（无变化不提交；45 天无提交时写 `heartbeat.txt` 防 Actions schedule 被停用）。也可在 Actions 页手动 `Run workflow`。
