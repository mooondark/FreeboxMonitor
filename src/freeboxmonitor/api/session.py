"""Freebox OS session, sharing FbxStat's application and token."""
import hashlib
import hmac
import json
import os
import threading
import time

import requests

APP_ID = "fr.fbxstat.app"
APP_NAME = "FbxStat"
APP_VERSION = "1.01"
DEVICE_NAME = "fbxstat"
TOKEN_FILE = os.path.expanduser("~/.fbxstat_token.json")
BASE_URL = "http://mafreebox.freebox.fr/api/v15/"
TIMEOUT = 10


class FreeboxError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class FreeboxSession:
    def __init__(self, token_file=TOKEN_FILE, http=None):
        self._token_file = token_file
        self._http = http or requests.Session()
        self._token = None
        self._lock = threading.Lock()     # Shared by the refresh thread and the UI thread
        self.permissions = {}

    def has_token(self):
        return os.path.exists(self._token_file)

    def register(self, waiting=lambda: None):
        """Ask the box for a token: the user must accept on the box screen."""
        result = self._call("POST", "login/authorize/", {
            "app_id": APP_ID, "app_name": APP_NAME, "app_version": APP_VERSION, "device_name": DEVICE_NAME})
        while True:
            status = self._call("GET", f"login/authorize/{result['track_id']}")["status"]
            if status == "granted":
                break
            if status != "pending":
                raise FreeboxError(status, f"Authorization {status}")
            waiting()
            time.sleep(1)
        with open(self._token_file, "w") as f:
            json.dump({"app_token": result["app_token"]}, f)

    def get(self, path):
        return self._authenticated("GET", path)

    def post(self, path, body):
        return self._authenticated("POST", path, body)

    def put(self, path, body):
        return self._authenticated("PUT", path, body)

    def delete(self, path):
        return self._authenticated("DELETE", path)

    def _authenticated(self, method, path, body=None):
        with self._lock:
            if self._token is None:
                self._login()
            try:
                return self._call(method, path, body, self._token)
            except FreeboxError as e:
                if e.code != "auth_required":
                    raise
            self._login()
            return self._call(method, path, body, self._token)

    def _login(self):
        try:
            with open(self._token_file) as f:
                app_token = json.load(f)["app_token"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise FreeboxError("no_token", f"Cannot read {self._token_file}: {e}") from e
        challenge = self._call("GET", "login/")["challenge"]
        password = hmac.new(app_token.encode(), challenge.encode(), hashlib.sha1).hexdigest()
        result = self._call("POST", "login/session/", {"app_id": APP_ID, "password": password})
        self._token = result["session_token"]
        self.permissions = result.get("permissions", {})

    def _call(self, method, path, body=None, token=None):
        headers = {"X-Fbx-App-Auth": token} if token else {}
        try:
            reply = self._http.request(method, BASE_URL + path, json=body, headers=headers, timeout=TIMEOUT).json()
        except (requests.RequestException, ValueError) as e:
            raise FreeboxError("unreachable", f"Freebox: {e}") from e
        if not reply.get("success"):
            code = reply.get("error_code", "unknown")
            raise FreeboxError(code, f"{reply.get('msg', 'Freebox error')} ({code})")
        return reply.get("result")
