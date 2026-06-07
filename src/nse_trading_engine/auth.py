"""Fyers OAuth authentication with automated flow."""

from __future__ import annotations

import http.server
import threading
import urllib.parse
import webbrowser
from typing import Optional

from fyers_apiv3 import fyersModel

from nse_trading_engine.config import PROJECT_ROOT, FyersConfig


class _OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    """HTTP handler to capture OAuth redirect with auth code."""

    auth_code: Optional[str] = None

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        code_list = params.get("auth_code", [])
        if code_list:
            _OAuthCallbackHandler.auth_code = code_list[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h2>Authentication successful!</h2>"
                b"<p>You can close this window and return to VS Code.</p></body></html>"
            )
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"No auth code received")

    def log_message(self, format: str, *args: object) -> None:
        pass


class FyersAuth:
    """Manage Fyers OAuth authentication."""

    def __init__(self, config: FyersConfig) -> None:
        self.config = config
        self._fyers: Optional[fyersModel.FyersModel] = None

    @property
    def fyers(self) -> fyersModel.FyersModel:
        if self._fyers is None:
            if not self.config.access_token:
                raise RuntimeError("Not authenticated. Call authenticate() first.")
            self._fyers = fyersModel.FyersModel(
                client_id=self.config.client_id,
                is_async=False,
                token=self.config.access_token,
                log_path="",
            )
        return self._fyers

    def authenticate(self) -> str:
        """Run OAuth flow: open browser, capture redirect, exchange for token."""
        if not self.config.is_configured:
            return (
                "Fyers API not configured. Set FYERS_CLIENT_ID and FYERS_SECRET_KEY "
                "in your .env file. Get credentials at https://myapi.fyers.in/dashboard/"
            )

        session = fyersModel.SessionModel(
            client_id=self.config.client_id,
            redirect_uri=self.config.redirect_uri,
            response_type="code",
            state="nse_trading_engine",
            secret_key=self.config.secret_key,
            grant_type="authorization_code",
        )

        auth_url = session.generate_authcode()

        # Start local server to capture callback
        _OAuthCallbackHandler.auth_code = None
        parsed = urllib.parse.urlparse(self.config.redirect_uri)
        port = parsed.port or 8080
        server = http.server.HTTPServer(("localhost", port), _OAuthCallbackHandler)
        server_thread = threading.Thread(target=server.handle_request, daemon=True)
        server_thread.start()

        webbrowser.open(auth_url)
        server_thread.join(timeout=120)
        server.server_close()

        if not _OAuthCallbackHandler.auth_code:
            return "Authentication timed out. Please try again."

        session.set_token(_OAuthCallbackHandler.auth_code)
        response = session.generate_token()

        try:
            token = response["access_token"]
        except (KeyError, TypeError):
            return f"Authentication failed: {response}"

        self.config.access_token = token
        self._fyers = None  # reset so next access uses new token
        self._save_token(token)
        return "Authentication successful! All trading tools are now available."

    def check_status(self) -> str:
        """Check current authentication status."""
        if not self.config.is_configured:
            return "NOT CONFIGURED: Set FYERS_CLIENT_ID and FYERS_SECRET_KEY in .env"
        if not self.config.is_authenticated:
            return "NOT AUTHENTICATED: Run authenticate() to log in"
        try:
            profile = self.fyers.get_profile()
            if profile.get("s") == "ok":
                name = profile.get("data", {}).get("name", "Unknown")
                return f"AUTHENTICATED as {name}"
            return f"TOKEN EXPIRED: {profile.get('message', 'Re-authenticate')}"
        except Exception as e:
            return f"ERROR: {e}"

    def _save_token(self, token: str) -> None:
        """Persist access token to .env file."""
        env_path = PROJECT_ROOT / ".env"
        lines: list[str] = []
        found = False
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("FYERS_ACCESS_TOKEN="):
                    lines.append(f"FYERS_ACCESS_TOKEN={token}")
                    found = True
                else:
                    lines.append(line)
        if not found:
            lines.append(f"FYERS_ACCESS_TOKEN={token}")
        env_path.write_text("\n".join(lines) + "\n")
