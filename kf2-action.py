#!/usr/bin/env python3
"""kf2-action — acción manual sobre un jugador en línea vía WebAdmin.

Uso:
  kf2-action.py players <KF2-1|KF2-2>                 # lista jugadores + acciones
  kf2-action.py mute|kick <KF2-1|KF2-2> <nombre>
  kf2-action.py ban <KF2-1|KF2-2> <steamid64>          # agrega ban (manual)
  kf2-action.py bans <KF2-1|KF2-2>                     # lista bans
  kf2-action.py steamid <KF2-1|KF2-2> <nombre>         # steamid64 de un jugador
  kf2-action.py do <KF2-1|KF2-2> <nombre> <accion>     # acción genérica del form
  kf2-action.py say <KF2-1|KF2-2> "mensaje"            # mensaje público (≤120)
  kf2-action.py players <srv> --json                   # jugadores en JSON

El daemon kf2-chatguard NO banea solo; este CLI es la vía de escalamiento
cuando Christian confirma desde la alerta de Telegram.
"""
import importlib.util
import json
import os
import re
import sys

_GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kf2-chatguard.py")
_spec = importlib.util.spec_from_file_location("kf2_chatguard", _GUARD)
_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_guard)
SERVERS, WebAdmin = _guard.SERVERS, _guard.WebAdmin
container_ip = _guard.Guard._container_ip


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    cmd, server = sys.argv[1], sys.argv[2]
    if server not in SERVERS:
        print("servidor desconocido:", server); return 2
    wa = WebAdmin(container_ip(SERVERS[server]["uuid"]), SERVERS[server]["port"])
    if not wa.login():
        print("login falló"); return 1

    if cmd == "players":
        rows = wa.players()
        if "--json" in sys.argv:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        if not rows:
            print("sin jugadores en línea")
        for r in rows:
            print(f"  {r['name']}  key={r['playerkey']}  acciones={r['actions']}")
        return 0

    if cmd in ("mute", "kick"):
        if len(sys.argv) < 4:
            print("falta el nombre"); return 2
        name = sys.argv[3]
        rows = wa.players()
        target = next((r for r in rows if r["name"].lower() == name.lower()), None)
        if not target:
            print(f"'{name}' no está en línea. En línea:", [r["name"] for r in rows])
            return 1
        want = "kick" if cmd == "kick" else "text"
        av = next((v for v in target["actions"] if want in v.lower()), None)
        if not av:
            print("acción no disponible; valores vistos:", target["actions"]); return 1
        ok, raw = wa.do_action(target["playerkey"], av)
        print(("OK " if ok else "FALLÓ ") + raw[:300])
        return 0 if ok else 1

    if cmd == "ban":
        if len(sys.argv) < 4:
            print("falta steamid64"); return 2
        sid = sys.argv[3]
        if not re.fullmatch(r"7656119\d{10}", sid):
            print("steamid64 inválido (formato 7656119XXXXXXXXX): " + sid)
            return 2
        wa._post("/ServerAdmin/policy/bans",
                 {"action": "add", "steamint64": sid})
        # Verificación REAL: la página del POST ecoa lo enviado (falso positivo
        # con IDs basura), así que se relee la lista de bans.
        page = wa._get("/ServerAdmin/policy/bans")
        added = sid in page
        print("ban agregado" if added else "no quedó registrado: " + page[:300])
        return 0 if added else 1

    if cmd == "bans":
        out = wa._get("/ServerAdmin/policy/bans")
        ids = re.findall(r"\b(7656119\d{10})\b", out)
        print("bans:", ids or "ninguno")
        return 0

    if cmd == "do":
        # acción genérica por clave del formulario (kick, sessionban, banip,
        # banid, mutevoice, unmutevoice) — es lo que usa el menú del bot
        if len(sys.argv) < 5:
            print("uso: do <KF2-1|KF2-2> <nombre> <accion>"); return 2
        name, act = sys.argv[3], sys.argv[4]
        rows = wa.players()
        target = next((r for r in rows if r["name"].lower() == name.lower()), None)
        if not target:
            print(f"'{name}' no está en línea. En línea:",
                  [r["name"] for r in rows])
            return 1
        av = next((k for k in target["actions"] if k.lower() == act.lower()), None)
        if not av:
            print("acción no disponible; disponibles:",
                  list(target["actions"])); return 1
        ok, raw = wa.do_action(target["playerkey"], av)
        print((f"OK: {name} <- {av}" if ok else f"FALLÓ: {av} -> ") + raw[:300])
        return 0 if ok else 1

    if cmd == "steamid":
        if len(sys.argv) < 4:
            print("falta el nombre"); return 2
        sid = wa.steamid_of(sys.argv[3])
        print(sid or f"sin steamid de '{sys.argv[3]}' (¿está en línea?)")
        return 0 if sid else 1

    if cmd == "say":
        if len(sys.argv) < 4:
            print("falta mensaje"); return 2
        print("enviado" if wa.say(sys.argv[3]) else "falló")
        return 0

    print("comando desconocido:", cmd); return 2


if __name__ == "__main__":
    sys.exit(main())
