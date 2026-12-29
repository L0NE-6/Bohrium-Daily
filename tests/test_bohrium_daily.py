#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bohrium Daily 离线单测（不访问网络）。"""

import base64
import json
import unittest

import bohrium_daily as bd


def _make_jwt(exp=4102444800):
    def seg(obj):
        raw = json.dumps(obj, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    return "%s.%s.sigabc" % (seg({"alg": "none", "typ": "JWT"}), seg({"exp": exp}))


JWT = _make_jwt()


class FakeResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code = status
        self._payload = payload if payload is not None else {}
        self.text = text

    def json(self):
        return self._payload


class FakeSession:
    """记录请求并按预设返回响应。"""

    def __init__(self, routes=None):
        self.routes = routes or {}
        self.calls = []

    def _pick(self, method, url):
        for key in ((method, url), (method, "*")):
            if key in self.routes:
                return self.routes[key]
        return FakeResponse(404, {})

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        return self._pick("GET", url)

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        return self._pick("POST", url)


class TokenParsingTests(unittest.TestCase):
    def test_extract_plain_jwt(self):
        self.assertEqual(JWT, bd.extract_token(JWT))

    def test_extract_from_cookie(self):
        self.assertEqual(JWT, bd.extract_token("brmToken=%s; other=1" % JWT))

    def test_extract_from_json(self):
        self.assertEqual(JWT, bd.extract_token(json.dumps({"brmToken": JWT})))

    def test_extract_from_bearer(self):
        self.assertEqual(JWT, bd.extract_token("Bearer " + JWT))

    def test_extract_empty(self):
        self.assertEqual("", bd.extract_token("not-a-token"))

    def test_jwt_expiry(self):
        self.assertEqual(4102444800, bd.jwt_expiry(JWT))
        self.assertEqual(0, bd.jwt_expiry("bad"))

    def test_load_accounts_parses_lines_and_notes(self):
        import os
        old = os.environ.get("BOHRIUM_TOKENS")
        os.environ["BOHRIUM_TOKENS"] = "%s\n备注:%s" % (JWT, JWT)
        try:
            accs = bd.load_accounts()
        finally:
            if old is None:
                os.environ.pop("BOHRIUM_TOKENS", None)
            else:
                os.environ["BOHRIUM_TOKENS"] = old
        self.assertEqual(2, len(accs))
        self.assertEqual(JWT, accs[0]["token"])
        self.assertEqual("备注", accs[1]["note"])

    def test_redact_hides_token(self):
        self.assertNotIn(JWT, bd.redact("token=" + JWT + " end"))


def _tasks(statuses):
    return [{"taskKey": k, "status": s, "rewardAmount": 100} for k, s in statuses]


class TaskFlowTests(unittest.TestCase):

    def test_run_tasks_claims_and_lights(self):
        keys = ["bohrium_science_space_web", "bohrium_science_space_client",
                "bohrium_literature_reading", "bohrium_academic_writing",
                "bohrium_science_space_app"]
        calls = {"list": 0}

        class S(FakeSession):
            def get(self, url, **kw):
                if url.endswith("/api/plaza/tasks"):
                    calls["list"] += 1
                    if calls["list"] == 1:
                        return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                            [(k, -1) for k in keys])}})
                    if calls["list"] == 2:
                        return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                            [(k, 0) for k in keys])}})
                    return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                        [(k, 1) for k in keys])}})
                if url.endswith("/portal-api/overview"):
                    return FakeResponse(200, {"user_id": 7, "org_id": 9})
                return FakeResponse(404, {})

            def post(self, url, **kw):
                self.calls.append(("POST", url, kw))
                if url.endswith("/api/plaza/tasks/claim"):
                    return FakeResponse(200, {"code": 0})
                if url.endswith("/api/v1/query-events"):
                    return FakeResponse(200, {"ok": True})
                if "chat/completions" in url:
                    return FakeResponse(200, text="data: x\n\n")
                return FakeResponse(404, {})

        s = S()
        logs = []
        tasks, summary = bd.run_tasks(s, JWT, logs.append)
        self.assertEqual(5, summary["done"])
        self.assertEqual(500, summary["earned"])
        self.assertEqual([], summary["left"])
        posts = [u for m, u, _ in s.calls if m == "POST"]
        self.assertTrue(any("tasks/claim" in u for u in posts))
        self.assertTrue(any("query-events" in u for u in posts))

    def test_run_tasks_does_not_claim_when_dry_run(self):
        s = FakeSession({
            ("GET", bd.CLUB + "/api/plaza/tasks"):
                FakeResponse(200, {"code": 0, "data": {"list": [
                    {"taskKey": "bohrium_science_space_web", "status": -1, "rewardAmount": 100}]}}),
        })
        logs = []
        _, summary = bd.run_tasks(s, JWT, logs.append, dry_run=True)
        self.assertEqual(0, summary["done"])
        self.assertEqual([], [c for c in s.calls if c[0] == "POST"])

    def test_run_tasks_raises_on_401(self):
        s = FakeSession({("GET", bd.CLUB + "/api/plaza/tasks"): FakeResponse(401, {})})
        with self.assertRaises(bd.BohriumError):
            bd.run_tasks(s, JWT, lambda m: None)


class RewardTests(unittest.TestCase):
    def test_academic_writing_claimed(self):
        s = FakeSession({
            ("GET", bd.WEB + "/api/academic-writing/upgrade-reward"): FakeResponse(200, {"received": False}),
            ("POST", bd.WEB + "/api/academic-writing/upgrade-reward"):
                FakeResponse(200, {"received": True, "newlyGranted": True}),
        })
        out = bd.claim_academic_writing(s, JWT)
        self.assertEqual("received", out[0])

    def test_academic_writing_already_done(self):
        s = FakeSession({
            ("GET", bd.WEB + "/api/academic-writing/upgrade-reward"): FakeResponse(200, {"received": True}),
        })
        self.assertEqual("done", bd.claim_academic_writing(s, JWT)[0])

    def test_client_register_received(self):
        s = FakeSession({
            ("GET", bd.WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop"):
                FakeResponse(200, {"code": 0, "data": {"newUserBenefitFirstLogin": True}}),
            ("POST", bd.WEB + "/platform-gateway/v1/membership/receive_photon"):
                FakeResponse(200, {"code": 0}),
        })
        self.assertEqual("received", bd.claim_client_register(s, JWT)[0])

    def test_client_register_ineligible(self):
        s = FakeSession({
            ("GET", bd.WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop"):
                FakeResponse(200, {"code": 0, "data": {"newUserBenefitFirstLogin": False}}),
        })
        self.assertEqual("ineligible", bd.claim_client_register(s, JWT)[0])

    def test_novice_tasks_report_done(self):
        s = FakeSession({
            ("GET", bd.WEB + "/platform-gateway/v1/novice_task/list?scene=novice_task_membership"):
                FakeResponse(200, {"code": 0, "data": {"tasks": [
                    {"taskKey": "a", "taskStatus": 2},
                    {"taskKey": "b", "taskStatus": 0},
                ]}}),
            ("POST", bd.WEB + "/platform-gateway/v1/novice_task/done"):
                FakeResponse(200, {"code": 0}),
        })
        out = bd.check_novice_tasks(s, JWT)
        self.assertEqual(1, out["done"])
        self.assertEqual(2, out["total"])
        self.assertEqual(1, out["claimed"])


class QueryTests(unittest.TestCase):
    def test_show_status_prints_quota_and_tasks(self):
        s = FakeSession({
            ("GET", bd.PORTAL + "/overview"): FakeResponse(200, {"user_id": 1, "org_id": 2}),
            ("GET", bd.WEB + "/platform-gateway/v1/benefits/quota/info"):
                FakeResponse(200, {"code": 0, "data": {"quotaTotal": 100, "quotaAvailable": 60,
                                                       "extraTotal": 5}}),
            ("GET", bd.WEB + "/platform-gateway/v1/membership/info"):
                FakeResponse(200, {"code": 0, "data": {"level": "Plus", "expireDate": "2027-01-01"}}),
            ("GET", bd.WEB + "/platform-gateway/v1/activity/invite/ref?activityId=2"):
                FakeResponse(200, {"code": 0, "data": {"ref": "ABC"}}),
            ("GET", bd.WEB + "/platform-gateway/v1/activity/invite/detail?activityId=2"):
                FakeResponse(200, {"code": 0, "data": {"invitedCount": 1, "maxInvites": 5,
                                                       "totalInviteReward": 500}}),
            ("GET", bd.CLUB + "/api/plaza/tasks"):
                FakeResponse(200, {"code": 0, "data": {"list": [
                    {"taskKey": "bohrium_science_space_web", "status": 1, "rewardAmount": 100}]}}),
        })
        logs = []
        bd.show_status(s, JWT, logs.append)
        text = "\n".join(logs)
        self.assertIn("会员光子 60/100", text)
        self.assertIn("Plus", text)
        self.assertIn("Web端 完成", text)


if __name__ == "__main__":
    unittest.main()


class CommunityOfflineTests(unittest.TestCase):
    def test_run_tasks_403_unavailable_does_not_raise(self):
        s = FakeSession({
            ("GET", bd.CLUB + "/api/plaza/tasks"): FakeResponse(
                403, {"code": 403, "error": {"msg": "「每日任务」临时下线，已暂停领取与光子发放。"}}
            ),
        })
        logs = []
        tasks, summary = bd.run_tasks(s, JWT, logs.append)
        self.assertEqual([], tasks)
        self.assertTrue(summary.get("unavailable"))
        self.assertIn("临时下线", "\n".join(logs))

    def test_run_tasks_401_still_raises(self):
        s = FakeSession({
            ("GET", bd.CLUB + "/api/plaza/tasks"): FakeResponse(401, {"code": 401}),
        })
        with self.assertRaises(bd.BohriumError):
            bd.run_tasks(s, JWT, lambda m: None)


class GatewayDailyTaskTests(unittest.TestCase):
    def test_fetch_quota_and_membership_send_bearer_and_platform(self):
        s = FakeSession({
            ("GET", bd.WEB + "/platform-gateway/v1/benefits/quota/info"):
                FakeResponse(200, {"code": 0, "data": {"quotaTotal": 10}}),
            ("GET", bd.WEB + "/platform-gateway/v1/membership/info"):
                FakeResponse(200, {"code": 0, "data": {"level": "Plus"}}),
        })
        bd.fetch_quota(s, JWT)
        bd.fetch_membership(s, JWT)
        self.assertEqual(2, len(s.calls))
        for _, _, kw in s.calls:
            headers = {k.lower(): v for k, v in kw["headers"].items()}
            self.assertEqual("Bearer " + JWT, headers.get("authorization"))
            self.assertEqual("web", headers.get("x-bohrium-platform"))

    def test_run_tasks_403_falls_back_to_gateway_daily_task(self):
        keys = ["bohrium_science_space_web", "bohrium_literature_reading"]
        calls = {"list": 0}

        class S(FakeSession):
            def get(self, url, **kw):
                self.calls.append(("GET", url, kw))
                if url.endswith("/api/plaza/tasks"):
                    return FakeResponse(403, {"code": 403, "error": {"msg": "临时下线"}})
                if url.endswith("/portal-api/overview"):
                    return FakeResponse(200, {"user_id": 7, "org_id": 9})
                return FakeResponse(404, {})

            def post(self, url, **kw):
                self.calls.append(("POST", url, kw))
                if url.endswith("/platform-gateway/v1/daily-task/list"):
                    calls["list"] += 1
                    if calls["list"] == 1:
                        return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                            [(k, -1) for k in keys])}})
                    if calls["list"] == 2:
                        return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                            [(k, 0) for k in keys])}})
                    return FakeResponse(200, {"code": 0, "data": {"list": _tasks(
                        [(k, 1) for k in keys])}})
                if url.endswith("/platform-gateway/v1/daily-task/claim"):
                    return FakeResponse(200, {"code": 0})
                if url.endswith("/api/v1/query-events"):
                    return FakeResponse(200, {"ok": True})
                return FakeResponse(404, {})

        s = S()
        logs = []
        tasks, summary = bd.run_tasks(s, JWT, logs.append)
        self.assertEqual(2, summary["done"])
        self.assertEqual(2, summary["claimed"])
        self.assertEqual(200, summary["earned"])
        claims = [c for c in s.calls if c[1].endswith("/daily-task/claim")]
        self.assertEqual(2, len(claims))
        self.assertEqual("bohrium-user-community", claims[0][2]["json"]["publisher"])
        self.assertTrue(any(c[1].endswith("/api/v1/query-events") for c in s.calls))

    def test_show_status_falls_back_to_gateway_list(self):
        s = FakeSession({
            ("GET", bd.PORTAL + "/overview"): FakeResponse(200, {"user_id": 1, "org_id": 2}),
            ("GET", bd.WEB + "/platform-gateway/v1/benefits/quota/info"):
                FakeResponse(200, {"code": 0, "data": {"quotaTotal": 100, "quotaAvailable": 60}}),
            ("GET", bd.CLUB + "/api/plaza/tasks"):
                FakeResponse(403, {"code": 403, "error": {"msg": "临时下线"}}),
            ("POST", bd.WEB + "/platform-gateway/v1/daily-task/list"):
                FakeResponse(200, {"code": 0, "data": {"list": [
                    {"taskKey": "bohrium_science_space_web", "status": 1, "rewardAmount": 100}]}}),
        })
        logs = []
        bd.show_status(s, JWT, logs.append)
        self.assertIn("Web端 完成", "\n".join(logs))
