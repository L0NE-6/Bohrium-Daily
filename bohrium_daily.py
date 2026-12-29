#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bohrium Daily — 玻尔每日任务 / 光子领取脚本
════════════════════════════════════════════

📌 这是什么
   一个脚本搞定 Bohrium（玻尔）的每日任务与奖励：

   · 社区每日任务 5 项：Web 端 / 客户端 / 文献阅读 / 学术写作 / App 端
     （GET /api/plaza/tasks → 未领取先 claim → 未完成发 query-events 点亮 → 回读确认）
   · 客户端任务回退：SciX 客户端通道发一条极短对话（X-SciX-Runtime: client）
   · 顺带奖励：学术写作升级赠送 20000 光子、「首次登录客户端」10000 光子、
     新手任务核验上报、被邀请人邀请进度补齐
     （10000 光子要求账号走过桌面客户端渠道首登 —— 用 bohrium_login.py 以
      channel=scix-desktop 登录一次即可解锁）
   · 查询：光子余额 / 会员到期 / 邀请进度 / 今日任务状态

🚀 使用方法（青龙面板三步）
   1. 上传脚本     bohrium_daily.py
   2. 设置变量     BOHRIUM_TOKENS = 每行一个 brmToken（也支持整段 Cookie 或 备注:token）
   3. 定时任务     0 8 * * *   （每天一次即可，任务按北京日重置）

⌨️ 命令行参数
   python bohrium_daily.py                全流程：任务 → 奖励 → 查询
   python bohrium_daily.py --query        只查询（光子 / 会员 / 邀请 / 任务状态）
   python bohrium_daily.py --tasks-only   只跑每日任务
   python bohrium_daily.py --rewards-only 只跑顺带奖励
   python bohrium_daily.py --dry-run      只读预览，不发任何写请求
   python bohrium_daily.py --only 2       只跑第 2 个账号
   python bohrium_daily.py --json         以 JSON 输出结果

🔑 环境变量
   BOHRIUM_TOKENS   【必填】账号令牌，每行一个（换行或 @ 分隔）：
                      · 直接粘贴 brmToken（eyJ 开头的 JWT）
                      · 或整段 Cookie（brmToken=eyJ...）
                      · 或「备注:eyJ...」
   BOHRIUM_STATE_DIR【可选】状态目录（默认 ~/.bohrium-daily）

⚠️ 说明
   · brmToken 是门户登录 JWT（约 90 天过期），来自 coding-plan.dp.tech 登录态；
     脚本在到期前会自动调用 refresh_token 续期并写回状态文件，环境变量里换成新值即可长期使用。
   · 日志不会打印完整 token（统一脱敏为 [token]）。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import uuid

try:
    import requests
except ImportError:  # pragma: no cover
    print("缺少依赖 requests：pip install requests")
    sys.exit(1)

__version__ = "1.1.3"

WEB = "https://www.bohrium.com"
PORTAL = "https://coding-plan.dp.tech/portal-api"
CLUB = "https://club.bohrium.com"
SB_CLOUD = "https://sb-cloud.dp.tech"
SIGMA_CHAT = WEB + "/bohrapi/v1/sigma-search/api/v1/scix/llm/chat/completions"
TASK_PUBLISHER = "bohrium-user-community"

STATE_DIR = os.environ.get("BOHRIUM_STATE_DIR") or os.path.expanduser("~/.bohrium-daily")
TOKEN_STORE = os.path.join(STATE_DIR, "bohrium_tokens.json")

TASK_LABEL = {
    "bohrium_science_space_web": "Web端",
    "bohrium_science_space_client": "客户端",
    "bohrium_literature_reading": "文献阅读",
    "bohrium_academic_writing": "学术写作",
    "bohrium_science_space_app": "App端",
}

TASK_STATUS = {-1: "未领", 0: "已领", 1: "完成"}


# ---------------------------------------------------------------- 基础工具

def mask(value: str, head: int = 6, tail: int = 4) -> str:
    """脱敏：只留首尾，避免 token 进日志。"""
    s = str(value or "")
    if not s:
        return ""
    if len(s) <= head + tail:
        return s[:2] + "…" if len(s) > 2 else s
    return s[:head] + "…" + s[-tail:]


def redact(text: str, limit: int = 200) -> str:
    """把文本里的 JWT / Key 抹掉，日志才安全。"""
    s = str(text or "")
    s = re.sub(r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}", "[token]", s)
    s = re.sub(r"cpa_[A-Za-z0-9_-]{8,}", "[key]", s)
    return s[:limit]


def extract_token(raw: str) -> str:
    """从各种粘贴形态里取出 brmToken：纯 JWT / Cookie / 备注:token / JSON。"""
    s = str(raw or "").strip()
    if not s:
        return ""
    # JSON: {"brmToken": "..."} 或 {"token": "..."}
    if s.startswith("{"):
        try:
            d = json.loads(s)
            for key in ("brmToken", "token", "access_token"):
                if d.get(key):
                    return extract_token(str(d[key]))
            md = d.get("metadata") or {}
            if isinstance(md, dict) and md.get("brmToken"):
                return extract_token(str(md["brmToken"]))
        except Exception:
            pass
    s = re.sub(r"^Bearer\s+", "", s, flags=re.I)
    m = re.search(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", s)
    if m:
        return m.group(0)
    m = re.search(r"brmToken=([^;\s\"']+)", s)
    if m:
        return m.group(1).strip()
    return ""


def jwt_expiry(token: str) -> int:
    """解 JWT 的 exp（秒），解不出来返回 0。"""
    try:
        part = str(token or "").split(".")[1]
        part += "=" * (-len(part) % 4)
        payload = json.loads(base64.urlsafe_b64decode(part))
        return int(payload.get("exp") or 0)
    except Exception:
        return 0


def load_accounts() -> list:
    """解析 BOHRIUM_TOKENS：每行一个，支持换行或 @ 分隔。"""
    raw = os.environ.get("BOHRIUM_TOKENS", "").strip()
    if not raw:
        return []
    items = []
    for line in raw.replace("@", "\n").splitlines():
        line = line.strip()
        if not line:
            continue
        note = ""
        if ":" in line and not line.startswith("eyJ") and "brmToken=" not in line:
            head, rest = line.split(":", 1)
            if "eyJ" in rest or "brmToken=" in rest:
                note, line = head.strip(), rest.strip()
        token = extract_token(line)
        if token:
            items.append({"note": note or "账号%d" % (len(items) + 1), "token": token})
    return items


# ---------------------------------------------------------------- HTTP 封装

def _session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    return s


def _json(resp):
    try:
        return resp.json()
    except Exception:
        return {}


def club_headers(token: str) -> dict:
    return {
        "accept": "application/json",
        "x-plaza-daily-task-gateway": "production",
        "cookie": "brmToken=%s" % token,
        "origin": "https://club.bohrium.com",
        "referer": "https://club.bohrium.com/",
    }


def web_headers(token: str, extra: dict | None = None) -> dict:
    h = {
        "accept": "application/json",
        "cookie": "brmToken=%s" % token,
        "authorization": "Bearer %s" % token,
        "origin": WEB,
        "referer": WEB + "/",
        # 少了这个头，/platform-gateway/* 会返回空结果（新手任务列表为空）—— 0.7.2 实测修复
        "x-bohrium-platform": "web",
    }
    if extra:
        h.update(extra)
    return h


class BohriumError(Exception):
    pass


def club_task_list(s, token):
    r = s.get(CLUB + "/api/plaza/tasks", headers=club_headers(token), timeout=20)
    if r.status_code == 403:
        j = _json(r)
        msg = str((j.get("error") or {}).get("msg") or j.get("msg") or "").strip()
        err = BohriumError("社区任务暂不可用：%s" % (msg or "HTTP 403"))
        err.unavailable = True
        raise err
    if r.status_code == 401:
        raise BohriumError("门户 Token 已失效")
    if r.status_code != 200:
        raise BohriumError("社区任务 HTTP %s" % r.status_code)
    j = _json(r)
    if j.get("code") != 0 or not isinstance((j.get("data") or {}).get("list"), list):
        raise BohriumError(str((j.get("error") or {}).get("msg") or "社区任务返回格式异常"))
    return j["data"]["list"]


def club_claim_all(s, token):
    r = s.post(CLUB + "/api/plaza/tasks/claim",
               headers=dict(club_headers(token), **{"content-type": "application/json"}),
               json={"publisher": "bohrium-user-community"}, timeout=20)
    if r.status_code in (401, 403):
        raise BohriumError("门户 Token 已失效")
    if r.status_code != 200:
        raise BohriumError("社区任务领取 HTTP %s" % r.status_code)
    j = _json(r)
    if j.get("code") != 0:
        raise BohriumError(str((j.get("error") or {}).get("msg") or "社区任务领取失败"))
    return True


def gateway_task_list(s, token):
    """platform-gateway 每日任务列表（社区任务下线后的新入口）。"""
    r = s.post(WEB + "/platform-gateway/v1/daily-task/list",
               headers=web_headers(token, {"content-type": "application/json"}),
               json={"publisher": TASK_PUBLISHER}, timeout=20)
    if r.status_code in (401, 403):
        raise BohriumError("门户 Token 已失效")
    if r.status_code != 200:
        raise BohriumError("每日任务 HTTP %s" % r.status_code)
    j = _json(r)
    data = j.get("data") or {}
    if j.get("code") != 0 or not isinstance(data.get("list"), list):
        raise BohriumError("每日任务返回格式异常")
    return data["list"]


def gateway_task_claim(s, token, task_key):
    r = s.post(WEB + "/platform-gateway/v1/daily-task/claim",
               headers=web_headers(token, {"content-type": "application/json"}),
               json={"publisher": TASK_PUBLISHER, "taskKey": task_key}, timeout=20)
    if r.status_code in (401, 403):
        raise BohriumError("门户 Token 已失效")
    if r.status_code != 200:
        raise BohriumError("每日任务领取 HTTP %s" % r.status_code)
    j = _json(r)
    if j.get("code") != 0:
        raise BohriumError("每日任务领取失败")
    return True


def portal_overview(s, token):
    r = s.get(PORTAL + "/overview",
              headers={"accept": "application/json", "x-bohrium-token": token}, timeout=20)
    if r.status_code in (401, 403):
        raise BohriumError("门户 Token 已失效")
    if r.status_code != 200:
        raise BohriumError("Bohrium 门户 HTTP %s" % r.status_code)
    return _json(r)


def send_query_event(s, token, user_id, org_id, task_key):
    """点亮一项每日任务：POST sb-cloud.dp.tech/api/v1/query-events。"""
    qid = str(uuid.uuid4())
    body = {
        "userId": user_id,
        "orgId": org_id,
        "queryId": qid,
        "queryTime": int(time.time()),
        "eventKey": "%s:%s:%s" % (user_id, org_id, qid),
        "task_key": task_key,
    }
    try:
        r = s.post(SB_CLOUD + "/api/v1/query-events", json=body, timeout=20,
                   headers={"authorization": "Bearer %s" % token,
                            "origin": WEB,
                            "accept": "application/json",
                            "content-type": "application/json"})
        j = _json(r)
        return bool(r.status_code == 200 and j.get("ok") is True)
    except Exception:
        return False


def run_client_task_turn(s, token):
    """客户端任务回退通道：SciX 客户端身份发一条极短对话。"""
    body = {
        "model": "dsflash-high",
        "messages": [{"role": "user", "content": "你好，请用一句话介绍你自己。"}],
        "max_tokens": 16,
        "stream": True,
        "queryTaskKey": "bohrium_science_space_client",
    }
    try:
        r = s.post(SIGMA_CHAT, json=body, timeout=40, stream=True,
                   headers={"authorization": "Bearer %s" % token,
                            "content-type": "application/json",
                            "accept": "text/event-stream",
                            "X-SciX-Runtime": "client"})
        if r.status_code != 200:
            return False
        _ = r.text[:1] if hasattr(r, "text") else ""
        return True
    except Exception:
        return False


def claim_academic_writing(s, token):
    """学术写作升级赠送 20000 光子：GET 查状态，未领则 POST。"""
    url = WEB + "/api/academic-writing/upgrade-reward"
    h = web_headers(token, {"referer": WEB + "/academic-writing"})
    try:
        r = s.get(url, headers=h, timeout=20)
        st = _json(r)
        if st.get("received") is True:
            return ("done", "")
        if st.get("received") is not False:
            return ("failed", "学术写作赠送状态异常")
        r2 = s.post(url, headers=h, timeout=20)
        pj = _json(r2)
        if r2.status_code == 200 and (pj.get("received") is True or pj.get("code") == 0):
            return ("received", "学术写作升级赠送 +20000") if pj.get("newlyGranted") is not False \
                else ("done", "")
        if pj.get("code") == 100001:
            return ("done", "")
        return ("failed", "学术写作赠送失败")
    except Exception as e:
        return ("failed", "学术写作赠送异常 %s" % redact(e, 60))


def claim_client_register(s, token):
    """「首次登录客户端」10,000 光子（client_register，幂等）。

    资格看 client-activity 的 newUserBenefitFirstLogin —— 账号必须走过
    桌面客户端渠道（channel=scix-desktop）的首登；没走过时也照样尝试一次
    receive_photon（幂等，服务端放行就领、不放行给提示）。
    """
    eligible = None
    try:
        r = s.get(WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop",
                  headers=web_headers(token), timeout=20)
        j = _json(r)
        if r.status_code == 200 and j.get("code") == 0:
            data = j.get("data") or {}
            eligible = bool(data.get("newUserBenefitFirstLogin")) and not data.get("hasOldActivityLogin")
    except Exception:
        pass
    try:
        r2 = s.post(WEB + "/platform-gateway/v1/membership/receive_photon",
                    json={"eventSubject": "client_register"},
                    headers=web_headers(token, {"content-type": "application/json"}), timeout=20)
        j2 = _json(r2)
        if r2.status_code == 200 and j2.get("code") == 0:
            return ("received", "客户端首次登录赠送 +10000")
        if j2.get("code") == 100001:
            return ("done", "")
        if eligible is False:
            return ("ineligible",
                    "未走桌面客户端渠道首登（用 bohrium_login.py 以 scix-desktop 登录一次再领）")
        msg = (j2.get("error") or {}).get("msg") or j2.get("msg") or ""
        return ("failed", "客户端注册赠送失败 %s" % redact(msg, 60))
    except Exception as e:
        return ("failed", "客户端注册赠送异常 %s" % redact(e, 60))


def check_novice_tasks(s, token):
    """新手任务：读列表，对 taskStatus==2 的项调用 done 核验上报。"""
    scene = "novice_task_membership"
    try:
        r = s.get(WEB + "/platform-gateway/v1/novice_task/list?scene=" + scene,
                  headers=web_headers(token), timeout=20)
        j = _json(r)
        if r.status_code != 200 or j.get("code") != 0:
            return None
        tasks = (j.get("data") or {}).get("tasks") or []
        if not tasks:
            return {"done": 0, "total": 0, "claimed": 0}
        claimed = 0
        for t in tasks:
            if int(t.get("taskStatus") or 0) != 2:
                continue
            r2 = s.post(WEB + "/platform-gateway/v1/novice_task/done",
                        json={"taskKey": t.get("taskKey"), "scene": scene},
                        headers=web_headers(token, {"content-type": "application/json"}), timeout=20)
            if r2.status_code == 200:
                claimed += 1
        done = sum(1 for t in tasks if int(t.get("taskStatus") or 0) >= 2)
        return {"done": done, "total": len(tasks), "claimed": claimed}
    except Exception:
        return None


def fetch_invite_detail(s, token):
    r = s.get(WEB + "/platform-gateway/v1/activity/invite/detail?activityId=2",
              headers=web_headers(token), timeout=20)
    if r.status_code == 401:
        raise BohriumError("门户 Token 已失效")
    j = _json(r)
    if j.get("code") != 0:
        raise BohriumError("邀请详情接口返回异常")
    return j.get("data") or {}


def fetch_invite_progress(s, token):
    r1 = s.get(WEB + "/platform-gateway/v1/activity/invite/ref?activityId=2",
               headers=web_headers(token), timeout=20)
    d = fetch_invite_detail(s, token)
    j1 = _json(r1)
    if j1.get("code") != 0:
        raise BohriumError("邀请接口返回异常")
    ref = str((j1.get("data") or {}).get("ref") or "")
    return {
        "ref": ref,
        "invited": int(d.get("invitedCount") or 0),
        "maxInvites": int(d.get("maxInvites") or 0),
        "reward": int(d.get("totalInviteReward") or 0),
        "invitee": d.get("invitee") or None,
        "url": (WEB + "/bohrscience/invite?ref=" + ref) if ref else "",
    }


def complete_invite_progress(s, token, log):
    """被邀请人进度补齐：按 completedCount/needCount 差额补 query-events。"""
    try:
        detail = fetch_invite_detail(s, token)
        invitee = detail.get("invitee") or {}
        if not invitee or invitee.get("status") != "bound" or invitee.get("expired"):
            return ""
        need = int(invitee.get("needCount") or 0)
        done = int(invitee.get("completedCount") or 0)
        if not need or done >= need:
            return ""
        ov = portal_overview(s, token)
        uid, oid = int(ov.get("user_id") or 0), int(ov.get("org_id") or 0)
        if not uid or not oid:
            return ""
        attempts = 0
        max_attempts = max(1, need - done) + 1
        while done < need and attempts < max_attempts:
            attempts += 1
            if not send_query_event(s, token, uid, oid, "bohrium_science_space_web"):
                break
            time.sleep(1.5)
            nxt = fetch_invite_detail(s, token)
            nd = int((nxt.get("invitee") or {}).get("completedCount") or 0)
            if nd > done:
                done = nd
            else:
                time.sleep(1.5)
                nxt2 = fetch_invite_detail(s, token)
                nd2 = int((nxt2.get("invitee") or {}).get("completedCount") or 0)
                if nd2 > done:
                    done = nd2
                else:
                    break
        if done >= need:
            return "邀请进度 %d/%d 已达成" % (done, need)
        if done > 0:
            return "邀请进度 %d/%d" % (done, need)
        return ""
    except Exception as e:
        log("   邀请进度补齐失败: %s" % redact(e, 60))
        return ""


def fetch_quota(s, token):
    r = s.get(WEB + "/platform-gateway/v1/benefits/quota/info",
              headers=web_headers(token), timeout=20)
    if r.status_code in (401, 403):
        raise BohriumError("门户 Token 已失效")
    j = _json(r)
    if j.get("code") != 0 or not j.get("data"):
        raise BohriumError("Bohrium 额度返回格式异常")
    return j["data"]


def fetch_membership(s, token):
    try:
        r = s.get(WEB + "/platform-gateway/v1/membership/info",
                  headers=web_headers(token), timeout=20)
        j = _json(r)
        if j.get("code") != 0:
            return None
        return j.get("data") or None
    except Exception:
        return None


def renew_portal_token(s, token):
    """用 refresh_token 接口续期门户 JWT（旧 token 不吊销，可多端共存）。"""
    try:
        r = s.post(WEB + "/platform-gateway/v1/account/refresh_token",
                   json={"businessLine": "bohrium", "token": token},
                   headers={"accept": "application/json",
                            "authorization": "Bearer %s" % token,
                            "cookie": "brmToken=%s" % token,
                            "x-bohrium-platform": "web",
                            "origin": WEB,
                            "content-type": "application/json"}, timeout=20)
        if r.status_code // 100 == 4:
            raise BohriumError("门户 Token 已失效")
        j = _json(r)
        if r.status_code != 200 or j.get("code") != 0:
            return ""
        tok = (j.get("data") or {}).get("token")
        return str(tok).strip() if isinstance(tok, str) else ""
    except BohriumError:
        raise
    except Exception:
        return ""


# ---------------------------------------------------------------- 状态文件

def load_state() -> dict:
    try:
        with open(TOKEN_STORE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state: dict) -> None:
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(TOKEN_STORE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        try:
            os.chmod(TOKEN_STORE, 0o600)
        except Exception:
            pass
    except Exception:
        pass


# ---------------------------------------------------------------- 业务主流程

def run_tasks(s, token, log, dry_run=False):
    """每日任务：领取 → 点亮 → 回读确认。返回 (tasks, summary)。"""
    source = "club"
    try:
        tasks = club_task_list(s, token)
    except BohriumError as e:
        if not getattr(e, "unavailable", False):
            raise
        log("   ⚠️ " + redact(e, 120))
        source = "gateway"
        try:
            tasks = gateway_task_list(s, token)
        except BohriumError as ge:
            log("   ⚠️ " + redact(ge, 120))
            return [], {
                "total": 0,
                "done": 0,
                "claimed": 0,
                "earned": 0,
                "left": [],
                "notes": [],
                "unavailable": True,
            }

    def reload_tasks():
        if source == "club":
            return club_task_list(s, token)
        return gateway_task_list(s, token)

    claimable = [t for t in tasks if t.get("status") == -1]
    if claimable and not dry_run:
        if source == "club":
            club_claim_all(s, token)
        else:
            for t in claimable:
                gateway_task_claim(s, token, t.get("taskKey"))
        tasks = reload_tasks()
    incomplete = [t for t in tasks if t.get("status") != 1]
    notes = []
    if incomplete and not dry_run:
        ov = portal_overview(s, token)
        uid, oid = int(ov.get("user_id") or 0), int(ov.get("org_id") or 0)
        if uid and oid:
            for t in incomplete:
                key = t.get("taskKey")
                ok = send_query_event(s, token, uid, oid, key)
                if key == "bohrium_science_space_client":
                    turn = run_client_task_turn(s, token)
                    if not ok and not turn:
                        notes.append(TASK_LABEL.get(key, key))
                elif not ok:
                    notes.append(TASK_LABEL.get(key, key))
            time.sleep(5)
            tasks = reload_tasks()
            if any(t.get("status") != 1 for t in tasks):
                time.sleep(3)
                tasks = reload_tasks()
        else:
            notes.append("缺少 user_id/org_id")
    done = [t for t in tasks if t.get("status") == 1]
    left = [TASK_LABEL.get(t.get("taskKey"), t.get("taskKey")) for t in tasks if t.get("status") != 1]
    earned = sum(int(t.get("rewardAmount") or 0) for t in done)
    summary = {
        "total": len(tasks),
        "done": len(done),
        "claimed": len(claimable),
        "earned": earned,
        "left": left,
        "notes": sorted(set(notes)),
    }
    if tasks:
        log("   今日任务 %d/%d 完成 · 到账 %s 光子%s%s" % (
            len(done), len(tasks), earned,
            (" · 未完成: " + "、".join(left)) if left else "",
            (" · 提交失败: " + "、".join(summary["notes"])) if summary["notes"] else ""))
    return tasks, summary


def run_rewards(s, token, log, dry_run=False):
    """顺带奖励：学术写作赠送 / 客户端注册赠送 / 新手任务 / 邀请进度。"""
    out = {}
    if dry_run:
        return out
    ac = claim_academic_writing(s, token)
    out["academic"] = ac
    if ac[0] == "received":
        log("   🎁 " + ac[1])
    elif ac[0] == "failed":
        log("   ⚠️ " + ac[1])
    cr = claim_client_register(s, token)
    out["client_register"] = cr
    if cr[0] == "received":
        log("   🎁 " + cr[1])
    elif cr[0] in ("failed", "ineligible"):
        log("   ⚠️ " + cr[1])
    nv = check_novice_tasks(s, token)
    out["novice"] = nv
    if nv and nv.get("total"):
        log("   🎁 新手任务 %d/%d%s" % (
            nv["done"], nv["total"],
            ("（核验上报 %d 项）" % nv["claimed"]) if nv.get("claimed") else ""))
    inv = complete_invite_progress(s, token, log)
    out["invite"] = inv
    if inv:
        log("   🎁 " + inv)
    return out


def show_status(s, token, log, tasks=None):
    """查询：光子 / 会员 / 邀请 / 任务状态。"""
    info = {}
    try:
        ov = portal_overview(s, token)
        info["user_id"] = ov.get("user_id")
        info["org_id"] = ov.get("org_id")
        nick = ov.get("nickname") or ov.get("nick_name") or ""
        if nick:
            log("   👤 昵称: %s" % nick)
    except Exception as e:
        log("   ⚠️ 门户信息读取失败: %s" % redact(e, 60))
    try:
        q = fetch_quota(s, token)
        total = q.get("quotaTotal")
        avail = q.get("quotaAvailable")
        extra = q.get("extraTotal")
        info["quota"] = q
        parts = []
        if total is not None:
            parts.append("会员光子 %s/%s" % (avail, total))
        if extra is not None:
            parts.append("额外光子 %s" % extra)
        if parts:
            log("   💰 " + " · ".join(parts))
    except Exception as e:
        log("   ⚠️ 光子读取失败: %s" % redact(e, 60))
    try:
        mem = fetch_membership(s, token)
        if mem:
            info["membership"] = mem
            log("   🏅 会员: %s%s" % (
                mem.get("level") or "?",
                (" · 到期 " + str(mem.get("expireDate"))) if mem.get("expireDate") else ""))
    except Exception:
        pass
    try:
        inv = fetch_invite_progress(s, token)
        info["invite"] = inv
        log("   🔗 邀请: 已邀 %s%s 人 · 已得 %s 光子" % (
            inv["invited"], ("/" + str(inv["maxInvites"])) if inv["maxInvites"] else "",
            inv["reward"]))
    except Exception:
        pass
    if tasks is None:
        try:
            tasks = club_task_list(s, token)
        except Exception:
            try:
                tasks = gateway_task_list(s, token)
            except Exception:
                tasks = None
    if tasks is not None:
        info["tasks"] = tasks
        rows = []
        for t in tasks:
            key = t.get("taskKey")
            st = t.get("status")
            rows.append("%s %s" % (TASK_LABEL.get(key, key), TASK_STATUS.get(st, str(st))))
        log("   📋 今日任务: " + (" · ".join(rows) if rows else "（无）"))
    return info


# ---------------------------------------------------------------- 入口

def run_account(acc, args, index):
    token = acc["token"]
    log = lambda m: print("[%s] %s" % (acc["note"], m))
    log("── 账号 %d · %s ──" % (index, mask(token)))
    s = _session()
    exp = jwt_expiry(token)
    if exp and exp < time.time() + 7 * 86400:
        new_token = renew_portal_token(s, token)
        if new_token:
            log("   🔄 门户 Token 已自动续期（有效期延长，新值已写入状态文件）")
            token = new_token
            state = load_state()
            state[acc["note"]] = {"token": new_token,
                                  "updated": time.strftime("%Y-%m-%d %H:%M")}
            save_state(state)
    if args.query:
        show_status(s, token, log)
        return {"ok": True}
    if not args.rewards_only:
        run_tasks(s, token, log, dry_run=args.dry_run)
    if not args.tasks_only:
        run_rewards(s, token, log, dry_run=args.dry_run)
    show_status(s, token, log)
    return {"ok": True}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bohrium Daily — 玻尔每日任务/光子领取")
    ap.add_argument("--query", action="store_true", help="只查询")
    ap.add_argument("--tasks-only", action="store_true", help="只跑每日任务")
    ap.add_argument("--rewards-only", action="store_true", help="只跑顺带奖励")
    ap.add_argument("--dry-run", action="store_true", help="只读预览，不发写请求")
    ap.add_argument("--only", type=int, default=0, help="只跑第 N 个账号（1 起）")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出")
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)

    accounts = load_accounts()
    if not accounts:
        print("❌ 未找到账号：请设置环境变量 BOHRIUM_TOKENS（每行一个 brmToken）")
        return 1
    if args.only:
        accounts = [accounts[args.only - 1]] if 0 < args.only <= len(accounts) else []
    print("Bohrium Daily v%s · 账号 %d 个" % (__version__, len(accounts)))
    results = []
    for i, acc in enumerate(accounts, 1):
        try:
            results.append(run_account(acc, args, i))
        except BohriumError as e:
            print("[%s] ❌ %s" % (acc["note"], redact(e, 120)))
            results.append({"ok": False, "error": redact(e, 120)})
        except Exception as e:  # noqa: BLE001
            print("[%s] ❌ 异常: %s" % (acc["note"], redact(e, 120)))
            results.append({"ok": False, "error": redact(e, 120)})
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
