import json

import pytest

from freeboxmonitor.api.session import FreeboxError, FreeboxSession


class Resp:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


class FakeHttp:
    """Transport stand-in: answers login, then replays the queued API replies."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.logins = 0

    def request(self, method, url, **kw):
        if url.endswith("/login/"):
            return Resp({"success": True, "result": {"challenge": "abc"}})
        if url.endswith("/login/session/"):
            self.logins += 1
            return Resp({"success": True, "result": {"session_token": "s", "permissions": {"parental": True}}})
        return Resp(self.replies.pop(0))


@pytest.fixture
def token_file(tmp_path):
    path = tmp_path / "token.json"
    path.write_text(json.dumps({"app_token": "t"}))
    return str(path)


def test_expired_session_is_reopened_once(token_file):
    http = FakeHttp([{"success": False, "error_code": "auth_required"}, {"success": True, "result": [1]}])
    session = FreeboxSession(token_file, http)
    assert session.get("lan/browser/pub/") == [1]
    assert http.logins == 2
    assert session.permissions == {"parental": True}


def test_refused_write_raises_with_the_box_message(token_file):
    http = FakeHttp([{"success": False, "error_code": "insufficient_rights", "msg": "Nope"}])
    with pytest.raises(FreeboxError) as error:
        FreeboxSession(token_file, http).put("x", {})
    assert error.value.code == "insufficient_rights" and "Nope" in str(error.value)


def test_unreachable_box_raises_freebox_error(token_file):
    import requests

    class Down:
        def request(self, *a, **kw):
            raise requests.ConnectionError("down")

    with pytest.raises(FreeboxError) as error:
        FreeboxSession(token_file, Down()).get("system/")
    assert error.value.code == "unreachable"


def test_new_authorization_forgets_the_old_session(token_file):
    http = FakeHttp([{"success": True, "result": [1]},
                     {"success": True, "result": {"app_token": "n", "track_id": 1}},
                     {"success": True, "result": {"status": "granted"}},
                     {"success": True, "result": [2]}])
    session = FreeboxSession(token_file, http)
    session.get("x/")
    session.register()
    session.get("x/")
    assert http.logins == 2
