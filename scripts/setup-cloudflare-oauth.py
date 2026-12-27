#!/usr/bin/env python3
"""Create a private Cloudflare OAuth client for a self-built Orange Cloud Android APK.

Required environment variables:
  CLOUDFLARE_API_TOKEN   API token with the account permission "OAuth Clients Write"
  CLOUDFLARE_ACCOUNT_ID  your Cloudflare account ID
  OAUTH_REDIRECT_URI     e.g. https://<user>.github.io/orange-cloud/oauth-callback/

Optional:
  CLIENT_NAME            defaults to "Orange Cloud OSS self-build"

The script reads the scope IDs from the Android app source so the client allows every
permission the app can request, then prints the new client_id. The client is private,
so only members of your Cloudflare account can authorize it (which is all you need for
personal use). It uses PKCE with no client secret.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.cloudflare.com/client/v4"
SCOPES_KT = Path(__file__).resolve().parents[1] / "apps/android/app/src/main/kotlin/jiamin/chen/orangecloud/core/auth/Scopes.kt"


def api(method: str, path: str, token: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "orange-cloud-oss-setup",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise SystemExit(f"Cloudflare API {method} {path} failed ({exc.code}): {detail}") from exc
    if not payload.get("success"):
        raise SystemExit(f"Cloudflare API {method} {path} failed: {json.dumps(payload.get('errors'), ensure_ascii=False)}")
    return payload


def main() -> None:
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    redirect_uri = os.environ.get("OAUTH_REDIRECT_URI", "").strip()
    client_name = os.environ.get("CLIENT_NAME", "Orange Cloud OSS self-build").strip()

    missing = [
        name
        for name, value in (
            ("CLOUDFLARE_API_TOKEN", token),
            ("CLOUDFLARE_ACCOUNT_ID", account_id),
            ("OAUTH_REDIRECT_URI", redirect_uri),
        )
        if not value
    ]
    if missing:
        raise SystemExit("Missing environment variables: " + ", ".join(missing))
    if not redirect_uri.startswith("https://"):
        raise SystemExit("OAUTH_REDIRECT_URI must be an https:// URL (Cloudflare OAuth requires it).")

    wanted = sorted(set(re.findall(r'const val \w+ = "([^"]+)"', SCOPES_KT.read_text(encoding="utf-8"))))
    if not wanted:
        raise SystemExit(f"No scopes found in {SCOPES_KT}")

    available = {item["id"] for item in api("GET", "/oauth/scopes", token).get("result", [])}
    scopes = [scope for scope in wanted if scope in available]
    unknown = sorted(set(wanted) - set(scopes))
    if unknown:
        print("Warning: these scopes are not available to this account/token and were skipped:")
        print("  " + " ".join(unknown))

    payload = api(
        "POST",
        f"/accounts/{account_id}/oauth_clients",
        token,
        {
            "client_name": client_name,
            "grant_types": ["authorization_code", "refresh_token"],
            "redirect_uris": [redirect_uri],
            "response_types": ["code"],
            "scopes": scopes,
            "optional_scopes": scopes,
            "token_endpoint_auth_method": "none",
        },
    )
    client_id = payload["result"]["client_id"]
    print()
    print("OAuth client created.")
    print(f"client_id:   {client_id}")
    print(f"redirect_uri: {redirect_uri}")
    print()
    print("Next: in GitHub, open Settings -> Secrets and variables -> Actions -> Secrets,")
    print(f"create a repository secret OAUTH_CLIENT_ID with value {client_id},")
    print(f"create a repository secret OAUTH_REDIRECT_URI with value {redirect_uri},")
    print("then run the 'Build Android OSS APK' workflow.")


if __name__ == "__main__":
    main()
