#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bohrium_login 离线单测（不访问网络）。"""

import unittest

import bohrium_login as bl


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code = status
        self._payload = payload if payload is not None else {}
        self.headers = headers or {}

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        return self.routes.get(("GET", url), FakeResponse(404))

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        return self.routes.get(("POST", url), FakeResponse(404))


import base64 as _b64
import json as _json


def _make_jwt(exp=4102444800):
    def seg(obj):
        return _b64.urlsafe_b64encode(_json.dumps(obj).encode()).rstrip(b"=").decode()
    return "%s.%s.sigabc" % (seg({"alg": "none"}), seg({"exp": exp}))


JWT = _make_jwt()


class LoginTests(unittest.TestCase):
    def test_login_sends_scix_desktop_channel(self):
        s = FakeSession({
            ("POST", bl.PLATFORM + "/api/account/v2/login/phone_code"):
                FakeResponse(200, {"code": 0, "data": {"token": JWT}}),
        })
        token = bl.login_by_phone_code(s, "13800000000", "123456")
        self.assertEqual(JWT, token)
        body = s.calls[0][2]["json"]
        self.assertEqual("scix-desktop", body["channel"])
        self.assertEqual("13800000000", body["phone"])
        self.assertEqual("123456", body["phoneCode"])

    def test_login_error_raises(self):
        s = FakeSession({
            ("POST", bl.PLATFORM + "/api/account/v2/login/phone_code"):
                FakeResponse(200, {"code": 1001, "error": {"msg": "验证码错误"}}),
        })
        with self.assertRaises(RuntimeError):
            bl.login_by_phone_code(s, "13800000000", "000000")

    def test_claim_client_gift_received(self):
        s = FakeSession({
            ("GET", bl.WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop"):
                FakeResponse(200, {"code": 0, "data": {"newUserBenefitFirstLogin": True}}),
            ("POST", bl.WEB + "/platform-gateway/v1/membership/receive_photon"):
                FakeResponse(200, {"code": 0}),
        })
        res = bl.claim_client_gift(s, JWT)
        self.assertTrue(res["ok"])
        self.assertTrue(res["eligible"])

    def test_claim_client_gift_already_claimed(self):
        s = FakeSession({
            ("GET", bl.WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop"):
                FakeResponse(200, {"code": 0, "data": {"newUserBenefitFirstLogin": True}}),
            ("POST", bl.WEB + "/platform-gateway/v1/membership/receive_photon"):
                FakeResponse(200, {"code": 100001}),
        })
        self.assertTrue(bl.claim_client_gift(s, JWT)["ok"])

    def test_claim_client_gift_not_eligible(self):
        s = FakeSession({
            ("GET", bl.WEB + "/bohrapi/v1/sigma-search/api/v1/scix/membership/client-activity?channel=scix-desktop"):
                FakeResponse(200, {"code": 0, "data": {"newUserBenefitFirstLogin": False}}),
            ("POST", bl.WEB + "/platform-gateway/v1/membership/receive_photon"):
                FakeResponse(200, {"code": 500, "msg": "未满足条件"}),
        })
        res = bl.claim_client_gift(s, JWT)
        self.assertFalse(res["ok"])
        self.assertFalse(res["eligible"])


class PhoneNormalizeTests(unittest.TestCase):
    def test_strips_plus86_and_separators(self):
        digits = "138" + "0013" + "8000"
        self.assertEqual(digits, bl.normalize_phone("+86 " + digits))
        self.assertEqual(digits, bl.normalize_phone("86" + digits))
        self.assertEqual(digits, bl.normalize_phone("138 0013 8000"))
        self.assertEqual(digits, bl.normalize_phone("138-0013-8000"))


if __name__ == "__main__":
    unittest.main()
