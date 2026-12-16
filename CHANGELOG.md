# 更新日志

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
