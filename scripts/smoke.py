"""API smoke test of the admin flow against a running server. See scripts/README.md.

Run it after `scripts/dev.sh` has started the API. It creates an app, agents and a template with a
random suffix, checks them, and deletes what it can at the end. With `--ws` it instead places one
whole voice call over the WebSocket. The server decides the providers; SMOKE_LIVE=1 only labels the result.
"""

import asyncio
import os
import secrets
import sys
from pathlib import Path

import httpx

BASE = os.environ.get("BASE_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE}/api/v1"
failures = 0  # counted by report(); the exit code is 1 when any check failed


def report(name: str, ok: bool, detail: str = "") -> None:
    """Print one PASS or FAIL line and count the failure."""
    global failures
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}".rstrip())


def skip(name: str, why: str) -> None:
    """Print a SKIP line for a check that needs something this run does not have (not a failure)."""
    print(f"SKIP  {name}  {why}")


def step(name: str, resp: httpx.Response, expect: int, extra: str = "") -> bool:
    """Check one HTTP response against the expected status; returns whether it matched."""
    ok = resp.status_code == expect
    detail = f"HTTP {resp.status_code}" + (f" {extra}" if extra else "")
    report(name, ok, detail + ("" if ok else f" {resp.text[:200]}"))
    return ok


def ws_main(email: str, password: str) -> int:
    """`--ws`: one call over the WebSocket. The server picks the providers; SMOKE_LIVE=1 labels it live."""
    # lets `scripts.live` import when this file runs as a plain script from the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.live.check_ws_call import ready_app, run_call  # reused, not copied

    label = "live" if os.environ.get("SMOKE_LIVE") == "1" else "stub"
    client = httpx.Client(timeout=30)
    try:
        r = client.post(f"{API}/auth/login", data={"username": email, "password": password})
        if not step("login", r, 200):
            return 1
        token = r.json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        events = asyncio.run(run_call(BASE, token, ready_app(client, API)))
        final = next(e for e in events if e["type"] == "transcript.final")
        is_stub = final["text"] == "stub transcript"
        report(f"ws call ({label})", is_stub == (label == "stub"), f"transcript={final['text']!r}")
    except Exception as exc:  # noqa: BLE001  # a smoke step reports, never tracebacks
        report(f"ws call ({label})", False, f"{type(exc).__name__}: {exc}"[:200])
    print(f"\n{'FAILED' if failures else 'OK'}: {failures} failure(s)")
    return 1 if failures else 0


def main() -> int:
    """The admin API walk-through: health, login, create and switch agents, prompt preview, then cleanup.

    Returns the process exit code: 0 when every check passed, 1 on any failure, 2 without credentials.
    """
    email, password = os.environ.get("ADMIN_EMAIL"), os.environ.get("ADMIN_PASSWORD")
    if not email or not password:
        print("Set ADMIN_EMAIL and ADMIN_PASSWORD (the admin printed by scripts/dev.sh).", file=sys.stderr)
        return 2
    if "--ws" in sys.argv[1:]:
        return ws_main(email, password)
    suffix = secrets.token_hex(3)
    client = httpx.Client(timeout=30)
    created: dict[str, str] = {}

    try:
        r = client.get(f"{BASE}/health")
        if not step("health", r, 200):
            return 1
        r = client.post(f"{API}/auth/login", data={"username": email, "password": password})
        if not step("login", r, 200):
            return 1
        client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        r = client.get(f"{API}/users/me")
        report("users/me is_superuser", r.status_code == 200 and r.json().get("is_superuser") is True)

        r = client.post(
            f"{API}/admin/templates",
            json={"name": f"smoke-tpl-{suffix}", "kind": "instructions", "body": "Be concise and polite."},
        )
        if step("create template", r, 201):
            created["template"] = r.json()["id"]
        r = client.post(f"{API}/admin/apps", json={"name": f"Smoke {suffix}", "slug": f"smoke-{suffix}"})
        if not step("create app", r, 201):
            return 1
        app_id = created["app"] = r.json()["id"]

        voice = {"model": "bulbul:v4-flash", "speaker": "simran_en_customer"}
        agent_body = {
            "languages": ["en-IN", "hi-IN"],
            "voice": voice,
            "model_params": {"temperature": 0.3, "max_tokens": 256},
        }
        orch = client.post(
            f"{API}/admin/apps/{app_id}/agents",
            json={
                **agent_body,
                "name": "Orchestrator",
                "slug": f"orch-{suffix}",
                "is_orchestrator": True,
                "instructions": "Route the caller to the right department.",
            },
        )
        dept = client.post(
            f"{API}/admin/apps/{app_id}/agents",
            json={
                **agent_body,
                "name": "Billing",
                "slug": f"billing-{suffix}",
                "instructions": "Answer billing questions.",
            },
        )
        step("create orchestrator agent", orch, 201)
        step("create department agent", dept, 201)
        if orch.status_code != 201 or dept.status_code != 201:
            return 1
        orch_id, dept_id = orch.json()["id"], dept.json()["id"]
        # only the department is recorded for cleanup: the orchestrator cannot be deactivated (409 by design)
        created["agents"] = dept_id

        r = client.get(f"{API}/admin/apps/{app_id}")
        report("app ready", r.status_code == 200 and r.json().get("ready") is True)

        r = client.post(
            f"{API}/admin/prompt-preview",
            json={"app_id": app_id, "instructions": "आप एक सहायक हैं। विनम्रता से जवाब दें।", "tone": "दोस्ताना"},
        )
        body = r.json() if r.status_code == 200 else {}
        layers = body.get("layers", [])
        step("prompt preview", r, 200, f"layers={len(layers)} total_tokens={body.get('total_tokens')}")
        total = body.get("total_tokens")
        report("prompt preview has layers and total", bool(layers) and isinstance(total, int) and total > 0)

        for label, target in (("to department", dept_id), ("back to orchestrator", orch_id)):
            r = client.post(f"{API}/admin/apps/{app_id}/orchestrator", json={"agent_id": target})
            ok = step(f"switch orchestrator {label}", r, 200)
            switched = ok and r.json().get("is_orchestrator") is True and r.json()["id"] == target
            report(f"orchestrator is {label.split()[-1]}", switched)

        r = client.get(f"{API}/admin/models")
        if r.status_code == 502:
            skip("list models", "Sarvam model list unavailable")
        else:
            step("list models", r, 200, f"n={len(r.json()) if r.status_code == 200 else '?'}")
        r = client.get(f"{API}/admin/prices")
        report(
            "list prices",
            r.status_code == 200 and len(r.json()) > 0,
            f"n={len(r.json()) if r.status_code == 200 else '?'} (run seed-prices if 0)",
        )

        plain_email = f"smoke-user-{suffix}@example.com"
        plain_pw = secrets.token_urlsafe(16)
        r = httpx.post(f"{API}/auth/register", json={"email": plain_email, "password": plain_pw}, timeout=30)
        if step("register non-admin user", r, 201):
            created["user"] = r.json()["id"]
            form = {"username": plain_email, "password": plain_pw}
            tok = httpx.post(f"{API}/auth/login", data=form, timeout=30).json().get("access_token", "")
            r = httpx.get(f"{API}/admin/apps", timeout=30, headers={"Authorization": f"Bearer {tok}"})
            step("non-admin gets 403 on admin route", r, 403)

        # a real model call that costs money, so it runs only when explicitly asked for
        if os.environ.get("SMOKE_LIVE_PROBE") == "1":
            r = client.post(
                f"{API}/admin/latency/probe",
                timeout=120,
                json={"model_ids": ["sarvam-105b-conversations"], "runs": 1},
            )
            tps = r.json()[0].get("tokens_per_s_p50") if r.status_code == 200 and r.json() else None
            report("live probe tokens_per_s_p50", tps is not None, f"HTTP {r.status_code} value={tps}")
        else:
            skip("live probe", "set SMOKE_LIVE_PROBE=1 (needs SARVAM_API_KEY on the server)")
    except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError) as exc:
        report("unexpected response", False, f"{type(exc).__name__}: {exc}"[:200])
    finally:
        cleanup(client, created)
    print(f"\n{'FAILED' if failures else 'OK'}: {failures} failure(s)")
    return 1 if failures else 0


def cleanup(client: httpx.Client, created: dict[str, str]) -> None:
    """Deactivate what the run created (best effort; never raises). Runs even when a check failed."""
    targets = [f"/admin/agents/{a}" for a in created.get("agents", "").split(",") if a]
    targets += [f"/admin/templates/{created['template']}"] if "template" in created else []
    targets += [f"/admin/apps/{created['app']}"] if "app" in created else []
    targets += [f"/users/{created['user']}"] if "user" in created else []
    done = 0
    for path in targets:
        try:
            done += client.delete(f"{API}{path}").status_code in (200, 204)
        except httpx.HTTPError:
            pass
    print(f"INFO  cleanup: {done}/{len(targets)} deactivated (app, department agent, template, user).")
    print("INFO  orchestrator left active by design (API forbids deactivating an orchestrator)")


if __name__ == "__main__":
    sys.exit(main())
