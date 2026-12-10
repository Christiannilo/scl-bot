#!/usr/bin/env python3
"""Canary de autenticación del WebAdmin KF2.

Objetivo: detectar AL MOMENTO que el login al WebAdmin se rompe (pass cambiada,
lockout, WebAdmin caído) y alertar UNA sola vez por cambio de estado — en vez
de martillar 1337 veces/día sin que nadie se dé cuenta durante 12h.

Uso (cron */10):  /opt/scl-bot/venv/bin/python3 /opt/scl-bot/kf2-auth-canary.py
State:            /opt/scl-bot/reports/auth-canary-state.json
Alertas:          vía SCL bot → SCL_ALERT_CHAT (mismo canal que chatguard).
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import http.cookiejar

ENV_PATH = "/root/.scl-bot.env"
STATE_PATH = "/opt/scl-bot/reports/auth-canary-state.json"
ADMIN_USER = "Admin"

SERVERS = {
    "KF2-1": {"uuid": "48261dfb-5c02-4630-af84-afa325b59b95", "port": 8082},
    "KF2-2": {"uuid": "6047cf29-ebb3-47e1-bba7-a3b98e4e14d6", "port": 8083},
}


def load_env(path=ENV_PATH):
    env = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    except OSError:
        pass
    return env


def container_ip(uuid):
    try:
        out = subprocess.run(
            ["docker", "inspect", "-f",
             "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", uuid],
            capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except Exception:
        return None


def login_ok(ip, port, password, timeout=8):
    """True si el login al WebAdmin responde con sesión (no loginform/403/error)."""
    base = f"http://{ip}:{port}/ServerAdmin/"
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    html = op.open(base, timeout=timeout).read().decode("utf-8", "replace")
    m = re.search(r'name="token"\s+value="([0-9A-Fa-f]+)"', html)
    if not m:
        return False  # página de login inesperada → WebAdmin no sano
    body = urllib.parse.urlencode({
        "token": m.group(1), "username": ADMIN_USER, "password": password,
        "remember": "-1", "password_hash": "",
    }).encode()
    try:
        resp = op.open(urllib.request.Request(base, data=body), timeout=timeout)
        out = resp.read().decode("utf-8", "replace")
        return "loginform" not in out
    except urllib.error.HTTPError:
        return False  # 403/401 → auth rota o lockout


def send_telegram(env, text):
    tok = env.get("SCL_BOT_TOKEN", "")
    chat = env.get("SCL_ALERT_CHAT", "")
    if not tok or not chat:
        print("WARN: sin SCL_BOT_TOKEN/SCL_ALERT_CHAT, alerta solo en log")
        return False
    payload = json.dumps({"chat_id": chat, "text": text[:3900]}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/sendMessage", data=payload,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        print(f"WARN: telegram falló: {e}")
        return False


def load_state():
    try:
        with open(STATE_PATH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_PATH)


def main():
    env = load_env()
    password = env.get("KF2_WEBADMIN_PASS") or env.get("KF2_ADMIN_PW")
    if not password:
        print("ERROR: sin KF2_WEBADMIN_PASS ni KF2_ADMIN_PW en " + ENV_PATH)
        return 2

    state = load_state()
    changed = False

    for name, cfg in SERVERS.items():
        ip = container_ip(cfg["uuid"])
        if not ip:
            ok, note = False, "sin IP de contenedor"
        else:
            try:
                ok = login_ok(ip, cfg["port"], password)
                note = "login OK" if ok else "login falla (403/rechazo)"
            except Exception as e:
                ok, note = False, f"error: {e}"

        prev = state.get(name, {}).get("up")
        state.setdefault(name, {})
        state[name]["up"] = ok
        state[name]["note"] = note
        state[name]["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")

        if prev is None:
            # primer chequeo: registrar sin alertar (no spam al instalar)
            print(f"{name}: {note} (baseline)")
        elif prev and not ok:
            changed = True
            print(f"{name}: ↓ CAÍDO — {note}")
            send_telegram(env,
                f"🚨 KF2 WebAdmin auth CAÍDO · {name}\n"
                f"Detalle: {note}\n"
                f"Chequeo: {state[name]['ts']}\n"
                f"→ Login roto: pass no alineada o lockout. "
                f"Revisa panel (ADMIN_PASS) y /root/.scl-bot.env (KF2_WEBADMIN_PASS).")
        elif not prev and ok:
            changed = True
            print(f"{name}: ↑ RECUPERADO — {note}")
            send_telegram(env,
                f"✅ KF2 WebAdmin auth RECUPERADO · {name}\n"
                f"Chequeo: {state[name]['ts']}")
        else:
            # sin cambio de estado → silencioso (evita spam)
            print(f"{name}: {note} (sin cambio)")

    save_state(state)
    return 0 if all(s.get("up") for s in state.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
