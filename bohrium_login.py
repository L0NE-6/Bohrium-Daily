#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bohrium Login — 玻尔「首次登录客户端」资格登录 + 领取 10,000 光子

背景
────
玻尔的「下载客户端，送 10,000 光子」奖励（接口里的 client_register）只认
**桌面客户端渠道**的首次登录：账号必须先通过 `channel=scix-desktop` 登录过一次，
`client-activity` 的 `newUserBenefitFirstLogin` 才会变成 true，之后
`POST /platform-gateway/v1/membership/receive_photon {eventSubject:"client_register"}`
才能领到 10,000 光子。

本脚本做两件事：
  1. 用手机验证码登录，并把登录渠道标成 `scix-desktop`（桌面客户端渠道）
  2. 登录成功后自动调用 receive_photon 领取 10,000 光子

用法
────
  # 1) 先看官方登录地址（浏览器里拿短信验证码，不要点登录）
  python bohrium_login.py --print-url

  # 2) 用手机号 + 短信验证码登录（渠道 = scix-desktop），并自动领 10,000 光子
  python bohrium_login.py --phone <手机号> --code 123456

  # 3) 已有 brmToken，只补领 10,000 光子
  python bohrium_login.py --claim

登录成功后 token 会写入 `bohrium_token.txt`（0600），可直接放进 BOHRIUM_TOKENS。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys

import requests

__version__ = "1.0.0"

PLATFORM = "https://platform.bohrium.com"
WEB = "https://www.bohrium.com"
LOGIN_PAGE = ("https://platform.bohrium.com/login?business=Bohrium"
              "&channel=scix-desktop&lang=zh-cn"
              "&redirect=https%3A%2F%2Fwww.bohrium.com%2F")

TOKEN_FILE = os.environ.get("BOHRIUM_TOKEN_FILE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "bohrium_token.txt")

DEVICE_PROFILE = base64.b64encode(json.dumps({
    "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                 "Chrome/131.0.0.0 Safari/537.36",
    "screenInfo": {"with": 1920, "height": 1080},
    "memory": 8,
}, separators=(",", ":")).encode()).decode()


def _session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    return s


def _json(r):
    try:
        return r.json()
    except Exception:
        return {}


def normalize_phone(raw: str) -> str:
    """规范化手机号：去掉空格 / 横线 / 括号 和 +86 / 86 前缀。"""
    import re
    s = re.sub(r"[\s()\-]", "", str(raw or ""))
    if s.startswith("+86"):
        s = s[3:]
    elif s.startswith("86") and len(s) == 13:
        s = s[2:]
    return s


def login_by_phone_code(s, phone: str, code: str, channel: str = "scix-desktop") -> str:
    """手机验证码登录，返回门户 JWT（brmToken）。

    channel 用 scix-desktop：这是「桌面客户端渠道」的标识，
    登录一次后账号才具备 client_register（送 10,000 光子）的领取资格。
    """
    body = {
        "businessLine": "bohrium",
        "refer": {},
        "channel": channel,
        "device": DEVICE_PROFILE,
        "sceneType": 2,
        "autoRegist": True,
        "isOversea": False,
        "phone": normalize_phone(phone),
        "phoneCode": str(code).strip(),
    }
    r = s.post(PLATFORM + "/api/account/v2/login/phone_code", json=body, timeout=25,
               headers={"accept": "application/json",
                        "content-type": "application/json",
                        "x-bohrium-platform": "web",
                        "origin": PLATFORM,
                        "referer": PLATFORM + "/login?business=Bohrium"})
    j = _json(r)
    code_num = 0 if j.get("code") is None else int(j.get("code"))
    if code_num != 0:
        msg = (j.get("error") or {}).get("msg") or j.get("msg") or ("登录失败 code=%s" % code_num)
        raise RuntimeError(msg)
    data = j.get("data") or {}
    token = data.get("token") or data.get("brmToken") or data.get("accessToken") or j.get("token") or ""
    if not token:
        cookie = r.headers.get("set-cookie") or ""
        if "brmToken=" in cookie:
            token = cookie.split("brmToken=", 1)[1].split(";", 1)[0]
    if not token:
        raise RuntimeError("登录未返回可用 JWT")
    return str(token).strip()


def claim_client_gift(s, token: str) -> dict:
    """领取「首次登录客户端」10,000 光子（client_register，幂等）。"""
    out = {"eligible": None, "code": None, "msg": ""}
    try:
        r = s.get(WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop",
                  timeout=20,
                  headers={"accept": "application/json", "cookie": "brmToken=%s" % token,
                           "authorization": "Bearer %s" % token,
                           "x-bohrium-platform": "web",
                           "origin": WEB, "referer": WEB + "/"})
        j = _json(r)
        if r.status_code == 200 and j.get("code") == 0:
            d = j.get("data") or {}
            out["eligible"] = bool(d.get("newUserBenefitFirstLogin")) and not bool(d.get("hasOldActivityLogin"))
    except Exception:
        pass
    try:
        r2 = s.post(WEB + "/platform-gateway/v1/membership/receive_photon",
                    json={"eventSubject": "client_register"}, timeout=20,
                    headers={"accept": "application/json",
                             "content-type": "application/json",
                             "cookie": "brmToken=%s" % token,
                             "authorization": "Bearer %s" % token,
                             "x-bohrium-platform": "web",
                             "origin": WEB, "referer": WEB + "/"})
        j2 = _json(r2)
        out["code"] = j2.get("code")
        out["msg"] = ((j2.get("error") or {}).get("msg") or j2.get("msg")
                      or j2.get("message") or "")
        if r2.status_code == 200 and j2.get("code") == 0:
            out["ok"] = True
        elif j2.get("code") == 100001:
            out["ok"] = True
            out["msg"] = out["msg"] or "已领取过或不可领"
        else:
            out["ok"] = False
    except Exception as e:
        out["ok"] = False
        out["msg"] = str(e)[:120]
    return out


def save_token(token: str, path: str = TOKEN_FILE) -> str:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(token + "\n")
        os.chmod(path, 0o600)
    except Exception:
        pass
    return path


def mask(t: str) -> str:
    t = str(t or "")
    return t[:10] + "…" + t[-6:] if len(t) > 20 else t


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bohrium 客户端渠道登录 + 领 10,000 光子")
    ap.add_argument("--phone", help="手机号")
    ap.add_argument("--code", help="短信验证码（去官网只取验证码，不要在官网点登录）")
    ap.add_argument("--channel", default="scix-desktop", help="登录渠道（默认 scix-desktop）")
    ap.add_argument("--print-url", action="store_true", help="打印官方登录地址")
    ap.add_argument("--claim", action="store_true", help="用已有 token 只领 10,000 光子")
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)

    if args.print_url:
        print("打开下面的地址登录（只用来收短信验证码，不要在页面里点登录）：")
        print("  " + LOGIN_PAGE)
        return 0

    s = _session()
    if args.claim:
        token = os.environ.get("BOHRIUM_TOKEN", "").strip()
        if not token and os.path.exists(TOKEN_FILE):
            token = open(TOKEN_FILE, encoding="utf-8").read().strip()
        if not token:
            print("❌ 没有可用 token：设置 BOHRIUM_TOKEN 或先跑一次登录")
            return 1
        res = claim_client_gift(s, token)
        print("领取结果:", json.dumps(res, ensure_ascii=False))
        return 0 if res.get("ok") else 1

    if not args.phone or not args.code:
        ap.print_help()
        print("\n提示：先 --print-url 拿短信验证码，再 --phone <手机号> --code 123456")
        return 1

    try:
        token = login_by_phone_code(s, args.phone, args.code, channel=args.channel)
    except Exception as e:
        print("❌ 登录失败:", str(e)[:160])
        return 1
    print("✅ 登录成功（channel=%s）" % args.channel)
    print("   brmToken:", mask(token))
    path = save_token(token)
    print("   已写入:", path, "（0600，可直接作为 BOHRIUM_TOKENS 的值）")
    res = claim_client_gift(s, token)
    if res.get("ok"):
        print("🎁 客户端首次登录 10,000 光子领取成功:", res.get("msg") or "已到账")
    else:
        print("⚠️ 10,000 光子未领到:", res.get("msg") or res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
