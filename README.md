# Bohrium Daily

**玻尔（Bohrium）每日任务 / 光子领取脚本 · 多账号 · 青龙友好 · 自动续期**

> 当前版本：**v1.1.0**（2026-12-16） · 每日 5 项社区任务 + 4 类顺带奖励 + 光子查询 + 客户端首登解锁 10,000 光子

---

## ✨ 这是什么

一个脚本搞定 Bohrium（玻尔）的每日任务和奖励：

| 类别 | 内容 |
|---|---|
| 📋 **每日任务 5 项** | Web 端 / 客户端 / 文献阅读 / 学术写作 / App 端 |
| 🎁 **顺带奖励** | 学术写作升级赠送 20000 光子、「下载客户端送 10,000 光子」（首次登录客户端）、新手任务核验、被邀请人邀请进度补齐 |
| 💰 **查询** | 光子余额 / 会员到期 / 邀请进度 / 今日任务状态 |
| 🔄 **自动续期** | 门户 JWT 快到期时自动调 `refresh_token` 续期并写入状态文件 |
| 🔐 **脱敏日志** | 所有日志不打印完整 token（统一 `[token]`） |

## 🚀 快速开始

```bash
pip install requests

export BOHRIUM_TOKENS='eyJhbGciOi...'          # 直接粘 brmToken（每行一个）
python bohrium_daily.py                        # 全流程
python bohrium_daily.py --query                # 只看状态
```

### 取 brmToken

登录 `https://coding-plan.dp.tech`，浏览器 DevTools → Application → Local Storage → `brmToken`。
它是一段 JWT（`eyJ` 开头，约 90 天过期）。

`BOHRIUM_TOKENS` 支持三种写法（每行一个，`@` 也可当分隔符）：

```
eyJhbGciOi...                     # 纯 JWT
brmToken=eyJhbGciOi...; other=1   # 整段 Cookie
主号:eyJhbGciOi...                # 备注:token
```

### 青龙面板

1. 上传 `bohrium_daily.py`
2. 环境变量 `BOHRIUM_TOKENS` = 每个账号一行
3. 定时任务：`0 8 * * *`（每天一次即可）

## ⌨️ 命令行

| 参数 | 说明 |
|---|---|
| （无） | 全流程：任务 → 奖励 → 查询 |
| `--query` | 只查询（光子 / 会员 / 邀请 / 任务状态） |
| `--tasks-only` | 只跑每日任务 |
| `--rewards-only` | 只跑顺带奖励 |
| `--dry-run` | 只读预览，不发任何写请求 |
| `--only N` | 只跑第 N 个账号（1 起） |
| `--json` | 以 JSON 输出结果 |
| `--version` | 打印版本 |

## 🔑 环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `BOHRIUM_TOKENS` | ✅ | 账号令牌，每行一个（支持换行 / `@` 分隔；纯 JWT / Cookie / `备注:token`） |
| `BOHRIUM_STATE_DIR` | ⬜ | 状态目录（默认 `~/.bohrium-daily`），自动续期的新 token 写在这里 |


## 📥 解锁「下载客户端，送 10,000 光子」

这项奖励（接口 `client_register`）只认**桌面客户端渠道**的首登 ——
账号必须走过 `channel=scix-desktop` 的登录，`client-activity` 的
`newUserBenefitFirstLogin` 才会变成 true，之后 `receive_photon` 才给 10,000 光子。

用 `bohrium_login.py` 走一次桌面渠道登录即可解锁：

```bash
python bohrium_login.py --print-url          # 看官方登录地址（只用来收短信验证码）
python bohrium_login.py --phone <手机号> --code 123456
# → 登录（channel=scix-desktop）→ 写 bohrium_token.txt → 自动领 10,000 光子

python bohrium_login.py --claim              # 已有 token，只补领
```

登录成功后 `bohrium_token.txt`（0600）里的值就是新的 `BOHRIUM_TOKENS`。

之后 `bohrium_daily.py` 每次运行都会自动检查并补领这项奖励（幂等，已领的静默跳过）。

## 🧩 每日任务流程

```
GET  club.bohrium.com/api/plaza/tasks          读任务列表（-1 未领 / 0 已领 / 1 完成）
  │  有 status=-1 → POST /api/plaza/tasks/claim 一键领取
  │  有 status!=1 → POST sb-cloud.dp.tech/api/v1/query-events 点亮（task_key）
  │                  客户端任务额外走 SciX 客户端通道（X-SciX-Runtime: client）
  └─ 轮询任务列表（5s → 3s）确认 status=1 → 统计到账光子
```

顺带奖励（每次运行自动检查，已领的静默跳过）：

- 学术写作升级赠送 20000 光子：`GET/POST /api/academic-writing/upgrade-reward`
- 桌面客户端注册赠送 10000 光子：`client-activity` → `receive_photon {eventSubject:"client_register"}`
- 新手任务：`novice_task/list` → 对 `taskStatus=2` 调 `novice_task/done`
- 被邀请人进度补齐：按 `invite/detail` 的 `completedCount/needCount` 差额补 `query-events`

## 📁 仓库结构

```
bohrium_daily.py                  # 主脚本
bohrium_login.py                  # 客户端渠道登录 + 领 10,000 光子
tests/test_bohrium_daily.py       # 17 个离线单测（不访问网络）
tests/test_bohrium_login.py       # 5 个离线单测
requirements.txt
CHANGELOG.md
README.md
```

## 🧪 测试

```bash
python -m unittest discover -s tests -v   # 22 个
```

## 📝 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。

## 📄 License

MIT
