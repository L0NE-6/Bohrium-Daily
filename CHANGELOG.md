# 更新日志

## v1.1.3 — 2026-12-29

- **修复**：`benefits/quota/info` 与 `membership/info` 补 `Authorization: Bearer` 与 `X-Bohrium-Platform: web` 头。平台已要求 Bearer（仅 Cookie 返回 401），原实现导致 `--query` 误报「门户 Token 已失效」、会员信息读取失败。
- **新增**：社区每日任务（club）返回 403「每日任务临时下线」时，自动回退 `platform-gateway/v1/daily-task/list` 与 `daily-task/claim`（新的每日任务接口）；`--query` 任务状态同样回退。
- **增强**：社区任务 403 暂停时按「暂不可用」降级，不再让整次任务流程报错。
- **测试**：新增额度/会员请求头、gateway 每日任务回退与查询回退用例，共 28 个离线单测通过。

## v1.1.2 — 2026-12-16

对照 magpie-bohrium-auth 0.7.2–0.7.6 补齐两处：

- **web 请求补 `X-Bohrium-Platform: web`**：`web_headers()` 之前没带这个头，
  `/platform-gateway/*`（新手任务列表等）可能返回空结果（0.7.2 实测修复）
- **手机号规范化**：`normalize_phone()` 去掉空格 / 横线 / 括号 和 `+86` / `86` 前缀，
  `bohrium_login.py --phone` 传 `+86 138-0013-8000` 也能登录
- 新增 1 个测试（23 个单测全过）

## v1.1.1 — 2026-12-16

- README 重写为 WorkBuddy-Daily 风格：居中徽章头图、30 秒速览、两种部署方式（青龙 + GitHub Actions）、
  登录工具、环境变量表、任务结果语义、任务清单、每日任务流程、智能特性、数据文件、报告示例、
  目录结构、版本与发布、隐私说明、免责声明、反馈与星轨
- 新增 `.github/workflows/bohrium.yml`：每天 08:13（北京时间）定时运行 + 手动触发
- 新增 `.github/workflows/test.yml`：push / PR 跑离线单测（带 `github.repository` guard，fork 不误跑）

## v1.1.0 — 2026-12-16

### 新增：`bohrium_login.py` —— 解锁「下载客户端，送 10,000 光子」

「首次登录客户端」奖励（`client_register`）只认**桌面客户端渠道**首登：
账号必须走过 `channel=scix-desktop` 的登录，`client-activity` 的
`newUserBenefitFirstLogin` 才会是 true。

- `bohrium_login.py`：
  - `--print-url` 打印官方桌面渠道登录地址
  - `--phone <手机号> --code <短信验证码>` 用手机验证码登录，**channel 标成 scix-desktop**
  - 登录成功后自动写 `bohrium_token.txt`（0600）并调用 `receive_photon` 领取 10,000 光子
  - `--claim` 用已有 token 只补领
- `bohrium_daily.py` 的 `claim_client_register`：先查 `client-activity` 资格，
  没资格也照样尝试一次 `receive_photon`（幂等），并给出「用 bohrium_login.py 登录一次」的提示
- 新增 `tests/test_bohrium_login.py`（5 个用例），全量 22 个单测通过

## v1.0.0 — 2026-12-16

首个版本。

- 每日社区任务 5 项：Web 端 / 客户端 / 文献阅读 / 学术写作 / App 端
  - 未领取先 `POST /api/plaza/tasks/claim` 一键领取
  - 未完成逐项 `POST sb-cloud.dp.tech/api/v1/query-events` 点亮
  - 客户端任务回退 SciX 客户端通道（`X-SciX-Runtime: client` + `queryTaskKey`）
  - 轮询任务列表确认完成并统计到账光子
- 顺带奖励：学术写作升级赠送 20000 光子、桌面客户端注册赠送 10000 光子、新手任务核验上报、被邀请人邀请进度补齐
- 查询：光子余额 / 会员到期 / 邀请进度 / 今日任务状态
- 门户 JWT 到期前自动 `refresh_token` 续期并写入状态文件
- 多账号：`BOHRIUM_TOKENS` 每行一个（支持纯 JWT / Cookie / `备注:token`）
- 日志脱敏：JWT / Key 一律 `[token]` / `[key]`
- CLI：`--query` / `--tasks-only` / `--rewards-only` / `--dry-run` / `--only N` / `--json`
- 17 个离线单测
