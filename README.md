<div align="center">

<sub><strong>L0NE-6 · DAILY SIGNAL</strong></sub>

# 🧪 Bohrium Daily

**玻尔（Bohrium）每日任务 · 光子领取脚本 · 单文件自包含 · 多账号 · 自动续期**

> 当前版本：**v1.1.3**（2026-12-29） · 最新更新：额度/会员接口补 Bearer 头（修复 `--query` 误报 Token 失效）+ 每日任务新接口回退

🔐 JWT 自动续期 · 📋 每日 5 项社区任务 · 🎁 4 类顺带奖励 · 💰 光子/会员/邀请查询 · 📥 客户端首登 10,000 光子 · 👥 多账号 · 🐧 青龙友好 · ☁️ GitHub Actions

<img src="https://img.shields.io/github/v/release/L0NE-6/Bohrium-Daily?style=for-the-badge&label=Release&color=2ea44f&logo=github" />
<img src="https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20%E9%9D%92%E9%BE%99-4EAA25?style=for-the-badge&logo=linux&logoColor=white" />
<img src="https://img.shields.io/badge/Deploy-%E9%9D%92%E9%BE%99%20%7C%20GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white" />
<img src="https://img.shields.io/badge/License-MIT-F472B6?style=for-the-badge" />
<a href="https://github.com/L0NE-6/Bohrium-Daily/releases"><img src="https://img.shields.io/badge/%E2%AC%87%20Download-Releases-2ea44f?style=for-the-badge&logo=github" /></a>

[✨ 速览](#-30-秒速览) · [🚀 青龙部署](#-部署方式一青龙面板三步) · [☁️ Actions](#-部署方式二github-actions零服务器--推荐) · [🔐 登录工具](#-登录工具bohrium_loginpy) · [🔧 环境变量](#-环境变量) · [📦 任务清单](#-任务清单) · [🧩 流程](#-每日任务流程) · [✦ 星轨](#-星轨-star-trail)

</div>

---

## ✨ 30 秒速览

| 维度 | 说明 |
| :--- | :--- |
| **做什么** | 自动完成玻尔每日任务 5 项（Web端 / 客户端 / 文献阅读 / 学术写作 / App端；社区任务下线时自动改走 platform-gateway 每日任务），顺带领取学术写作升级赠送、客户端首登赠送、新手任务、邀请进度补齐 |
| **输入** | `BOHRIUM_TOKENS`（每行一个 brmToken，支持换行 / `@` 分隔、纯 JWT / Cookie / `备注:token`） |
| **输出** | 中文分账号报告：任务完成数、到账光子、光子余额、会员到期、邀请进度、今日任务状态 |
| **部署** | 青龙面板、GitHub Actions、Windows / Linux 本地运行 |
| **依赖** | Python 3.9+；只依赖 `requests` |
| **成功判据** | 任务状态以任务列表回读为准（`status=1` 才算完成）；奖励以接口返回 + 光子余额为准，不以单个 HTTP 200 冒充成功 |

## ✨ 这是什么

一个脚本搞定 **玻尔（Bohrium）每日任务 + 光子奖励** 的全部自动化：**JWT 自动续期 → 任务列表 → 一键领取 → 点亮 5 项任务 → 顺带奖励 → 回读确认 → 光子/会员/邀请查询**，全流程无人值守，重复运行只补缺口、不重复领取。

> 🎯 一句话：**配一个 brmToken，剩下交给它。**
>
> 📦 **单文件自包含**：青龙上传一个 `bohrium_daily.py` 即可运行，无需任何配套模块。
>
> ☁️ **云端部署**：也支持 **GitHub Actions**，但**本仓库的定时签到 workflow 默认关闭**（`disabled_manually`，避免账号凭据放 GitHub）——推荐在自己的青龙里跑。
>
> ⬇️ **不想用 git？** 直接到 **[Releases](https://github.com/L0NE-6/Bohrium-Daily/releases)** 下载：完整包 zip、单文件 `bohrium_daily.py` / `bohrium_login.py`——每个包都附 SHA256 校验值。

---

## 🚀 部署方式一：青龙面板（三步）

1. **上传脚本**：把 `bohrium_daily.py` 放到青龙脚本目录（或直接粘贴内容）
2. **设置变量**：环境变量 `BOHRIUM_TOKENS` = 每个账号一行（见下）
3. **定时任务**：`0 8 * * *`（每天一次即可，任务按北京日重置）

```bash
# 依赖（仅一个）
pip install requests

# 本地跑
export BOHRIUM_TOKENS='eyJhbGciOi...'
python bohrium_daily.py
```

### 如何获取 `BOHRIUM_TOKENS`

登录 `https://coding-plan.dp.tech` → 浏览器 DevTools → Application → Local Storage → `brmToken`（`eyJ` 开头的 JWT，约 90 天过期）。

`BOHRIUM_TOKENS` 支持三种写法（每行一个，`@` 也可当分隔符）：

```
eyJhbGciOi...                     # 纯 JWT
brmToken=eyJhbGciOi...; other=1   # 整段 Cookie
主号:eyJhbGciOi...                # 备注:token
```

> 🔄 **自动续期**：脚本在 JWT 到期前 7 天内会自动调 `refresh_token` 续期，并把新值写入状态文件 `bohrium_tokens.json`（默认在 `~/.bohrium-daily/`，可用 `BOHRIUM_STATE_DIR` 改）。环境变量里换成新值即可长期使用。

---

## ☁️ 部署方式二：GitHub Actions（可选 · 默认关闭）

> [!NOTE]
> 本仓库的定时签到 workflow（`bohrium.yml`）已手动停用（`disabled_manually`）：账号凭据放 GitHub Secrets 有泄露风险，作者推荐用青龙执行。要用 GitHub Actions 就自行到 Actions 页 Enable。

### 第 1 步：添加 Secret

仓库 → Settings → Secrets and variables → Actions → New repository secret：

| Secret 名称 | 值 |
| :--- | :--- |
| `BOHRIUM_TOKENS` | 每个账号一行 brmToken |

### 第 2 步：开启 Actions

仓库 → Actions → 启用 workflows（首次需要点一次 Enable）。

### 第 3 步：手动跑一次验证

Actions → `🧪 Bohrium Daily` → Run workflow。

### 内置定时（北京时间）

```yaml
schedule:
  - cron: "13 0 * * *"    # 每天 08:13（北京时间，UTC+8）
```

> GitHub 的 schedule 可能延迟，不能保证准点；错过窗口时手动点一次 Run workflow 即可。

---

## 🔐 登录工具：`bohrium_login.py`

### 解锁「下载客户端，送 10,000 光子」

这项奖励（接口 `client_register`）只认**桌面客户端渠道**的首登 —— 账号必须走过
`channel=scix-desktop` 的登录，`client-activity` 的 `newUserBenefitFirstLogin`
才会变成 true，之后 `receive_photon` 才给 10,000 光子。

```bash
# 1) 看官方登录地址（浏览器里只用来收短信验证码，不要在页面里点登录）
python bohrium_login.py --print-url

# 2) 手机号 + 短信验证码登录（渠道 = scix-desktop）→ 自动领 10,000 光子
python bohrium_login.py --phone <手机号> --code 123456

# 3) 已有 token，只补领
python bohrium_login.py --claim
```

登录成功后 `bohrium_token.txt`（0600）里的值就是新的 `BOHRIUM_TOKENS`。

> 之后 `bohrium_daily.py` 每次运行都会自动检查并补领这项奖励（幂等，已领的静默跳过）。
> 如果还没走桌面渠道首登，日志会提示：`未走桌面客户端渠道首登（用 bohrium_login.py 以 scix-desktop 登录一次再领）`。

---

## ⌨️ 命令行参数

| 参数 | 说明 |
| :--- | :--- |
| （无） | 全流程：任务 → 奖励 → 查询 |
| `--query` | 只查询（光子 / 会员 / 邀请 / 任务状态） |
| `--tasks-only` | 只跑每日任务 |
| `--rewards-only` | 只跑顺带奖励 |
| `--dry-run` | 只读预览，不发任何写请求 |
| `--only N` | 只跑第 N 个账号（1 起） |
| `--json` | 以 JSON 输出结果 |
| `--version` | 打印版本 |

---

## 🔧 环境变量

| 变量 | 必填 | 说明 |
| :--- | :---: | :--- |
| `BOHRIUM_TOKENS` | ✅ | 账号令牌，每行一个（换行 / `@` 分隔；纯 JWT / Cookie / `备注:token`） |
| `BOHRIUM_STATE_DIR` | ⬜ | 状态目录（默认 `~/.bohrium-daily`）；自动续期后的 token 写在这里的 `bohrium_tokens.json` |
| `BOHRIUM_TOKEN` | ⬜ | 单账号 token（`bohrium_login.py --claim` 用；不设则读 `bohrium_token.txt`） |
| `BOHRIUM_TOKEN_FILE` | ⬜ | `bohrium_login.py` 写入/读取 token 的文件路径（默认脚本同级 `bohrium_token.txt`） |

> 🔐 日志不会打印完整 token：JWT 统一脱敏成 `[token]`，Key 脱敏成 `[key]`。

---

## 🧭 任务结果语义

| 结果 | 含义 |
| :--- | :--- |
| `今日任务 N/N 完成 · 到账 X 光子` | 任务列表回读 `status=1` 的项数 / 到账合计 |
| `未完成: ...` | 还有任务没点亮（会列出中文名） |
| `提交失败: ...` | query-events 没被受理（会列出中文名） |
| `🎁 学术写作升级赠送 +20000` | 学术写作赠送已到账 |
| `🎁 客户端首次登录赠送 +10000` | 客户端首登赠送已到账 |
| `🎁 新手任务 a/b（核验上报 N 项）` | 新手任务进度 / 本轮上报数 |
| `🎁 邀请进度 a/b` | 被邀请人邀请进度 |

---

## 📦 任务清单

### 📋 每日社区任务（5 项 · 全自动）

| # | 任务 | task_key | 做法 |
| :---: | :--- | :--- | :--- |
| 1 | Web端 | `bohrium_science_space_web` | `POST sb-cloud.dp.tech/api/v1/query-events` |
| 2 | 客户端 | `bohrium_science_space_client` | query-events + SciX 客户端通道（`X-SciX-Runtime: client`） |
| 3 | 文献阅读 | `bohrium_literature_reading` | query-events |
| 4 | 学术写作 | `bohrium_academic_writing` | query-events |
| 5 | App端 | `bohrium_science_space_app` | query-events |

流程：`GET club.bohrium.com/api/plaza/tasks` 读列表（`-1` 未领 / `0` 已领 / `1` 完成）→ 有 `-1` 先 `POST /api/plaza/tasks/claim` 一键领取 → 未完成的逐个发 `query-events` → 轮询任务列表（5s → 3s）确认 `status=1`。

2026-12 起社区任务接口会返回 403「「每日任务」临时下线」，脚本自动回退 `POST platform-gateway/v1/daily-task/list`（`{"publisher":"bohrium-user-community"}`）与 `POST platform-gateway/v1/daily-task/claim`（带 `Authorization: Bearer` 与 `X-Bohrium-Platform: web`），任务字段仍是 `taskKey / status / rewardAmount`。

### 🎁 顺带奖励（每次运行自动检查 · 幂等）

| 奖励 | 接口 | 说明 |
| :--- | :--- | :--- |
| 学术写作升级赠送 20000 光子 | `GET/POST /api/academic-writing/upgrade-reward` | 未领则 POST |
| 首次登录客户端 10000 光子 | `client-activity` → `receive_photon {eventSubject:"client_register"}` | 需桌面客户端渠道首登（见 `bohrium_login.py`） |
| 新手任务 | `novice_task/list` → `novice_task/done` | 对 `taskStatus=2` 的项上报 |
| 被邀请人邀请进度补齐 | `invite/detail` → `query-events` | 按 `completedCount/needCount` 差额补 |

### 💰 查询

- 光子余额：`benefits/quota/info`（会员光子 / 额外光子）
- 会员到期：`membership/info`
- 邀请进度：`activity/invite/ref` + `invite/detail`
- 今日任务状态：`club.bohrium.com/api/plaza/tasks`

---

## 🧩 每日任务流程

```
GET  club.bohrium.com/api/plaza/tasks          读任务列表（-1 未领 / 0 已领 / 1 完成）
  │  有 status=-1 → POST /api/plaza/tasks/claim 一键领取
  │  有 status!=1 → POST sb-cloud.dp.tech/api/v1/query-events 点亮（task_key）
  │                  客户端任务额外走 SciX 客户端通道（X-SciX-Runtime: client）
  └─ 轮询任务列表（5s → 3s）确认 status=1 → 统计到账光子
```

顺带奖励（每次运行自动检查，已领的静默跳过）：

- 学术写作升级赠送 20000 光子
- 桌面客户端注册赠送 10000 光子
- 新手任务核验上报
- 被邀请人邀请进度补齐

---

## 🧠 智能特性

- **🔐 JWT 自动续期**：到期前 7 天内自动调 `refresh_token`，新 token 写入状态文件（0600）
- **📋 任务状态以 API 为准**：`status=1` 才算完成，不把 HTTP 200 当成功
- **♻️ 幂等**：已领奖、已领取的奖励静默跳过，重复运行不重复操作
- **🔁 自动重试**：网络抖动自动重试，4xx 不重试
- **👥 多账号**：`BOHRIUM_TOKENS` 每行一个，`--only N` 单独跑某个账号
- **🔒 脱敏**：日志不打印完整 token / Key
- **🧾 JSON 输出**：`--json` 便于接入其它自动化

---

## 🗂️ 数据文件说明

| 文件 | 位置 | 说明 |
| :--- | :--- | :--- |
| `bohrium_tokens.json` | `$BOHRIUM_STATE_DIR`（默认 `~/.bohrium-daily/`） | 自动续期后的 token 记录（0600，已 `.gitignore`） |
| `bohrium_token.txt` | 脚本同级（`bohrium_login.py` 写入） | 登录得到的 token（0600，已 `.gitignore`） |

---

## 📊 报告示例

```
Bohrium Daily v1.1.3 · 账号 1 个
[主号] ── 账号 1 · eyJhbG…3f9a ──
[主号]   今日任务 5/5 完成 · 到账 500 光子
[主号]   🎁 学术写作升级赠送 +20000
[主号]   🎁 新手任务 3/3（核验上报 1 项）
[主号]   💰 会员光子 19880/20000 · 额外光子 10000
[主号]   🏅 会员: Plus · 到期 2027-03-01
[主号]   🔗 邀请: 已邀 2/5 人 · 已得 1000 光子
[主号]   📋 今日任务: Web端 完成 · 客户端 完成 · 文献阅读 完成 · 学术写作 完成 · App端 完成
```

---

## 📁 目录结构

```
Bohrium-Daily/
├── .github/
│   └── workflows/
│       ├── bohrium.yml          # GitHub Actions 定时工作流
│       └── test.yml             # 离线单测
├── bohrium_daily.py             # 主脚本（每日任务 / 奖励 / 查询）
├── bohrium_login.py             # 登录工具（桌面渠道首登 + 领 10,000 光子）
├── tests/
│   ├── test_bohrium_daily.py    # 22 个离线单测
│   └── test_bohrium_login.py    # 6 个离线单测
├── requirements.txt             # 依赖（仅 requests）
├── .gitignore                   # 屏蔽凭据/运行数据
├── CHANGELOG.md                 # 更新日志
├── LICENSE                      # MIT 许可证
└── README.md
```

---

## 📦 版本与发布

- **当前发布版**：`v1.1.3`（2026-12-29，Bearer 头修复 + 每日任务新接口回退）
- **每次更新单独发一个 Release**：编号 `v1.0.0` → `v1.1.0` …依次递增，**历史版本保留可下载**
- 每个 Release 都带完整包 zip、各脚本单文件、`notes.md` 与 `SHA256SUMS.txt` 校验文件
- 下载页：<https://github.com/L0NE-6/Bohrium-Daily/releases>

---

## 🔒 隐私说明

脚本**不含任何账号、手机号、Token 或设备信息**，所有凭据均由环境变量（或 GitHub Secrets）注入。请妥善保管你的 `bohrium_tokens.json`、`bohrium_token.txt`——这些文件均已被 `.gitignore` 屏蔽，**切勿手动提交**。

---

## ⚠️ 免责声明

本项目仅供 **学习与个人自动化** 使用。请遵守 Bohrium 服务条款，使用风险自负。

---

## 💬 反馈与贡献

遇到问题、有功能建议，或者发现了更好的实现方式，欢迎：

- 提交 [Issue](https://github.com/L0NE-6/Bohrium-Daily/issues) —— 报 bug、提需求
- 发起 [Pull Request](https://github.com/L0NE-6/Bohrium-Daily/pulls) —— 直接贡献代码

> 提 Issue 时如果能附上**运行日志**和**复现步骤**，定位会快很多 🙏

---

## ✦ 星轨 Star Trail

> 每一次 Star 都是一枚信号灯。这里记录 Bohrium Daily 的轨迹，也提醒我继续把自动化做得更稳、更透明。

<a href="https://star-history.com/#L0NE-6/Bohrium-Daily&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=L0NE-6/Bohrium-Daily&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=L0NE-6/Bohrium-Daily&type=Date" />
    <img alt="Bohrium Daily Star Trail" src="https://api.star-history.com/svg?repos=L0NE-6/Bohrium-Daily&type=Date" />
  </picture>
</a>

---

<div align="center">
  <sub>L0NE-6 · DAILY SIGNAL &nbsp;|&nbsp; 点个 <b>Star</b>，让下一轮自动化有迹可循 ✨</sub>
</div>
