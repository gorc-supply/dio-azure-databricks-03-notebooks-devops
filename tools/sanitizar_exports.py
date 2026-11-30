"""Limpa os notebooks exportados (exports/) antes de irem para o repositório público.

Uso: tools/.venv/Scripts/python.exe tools/sanitizar_exports.py

O HTML do Databricks embute o notebook inteiro em base64 (__DATABRICKS_NOTEBOOK_MODEL), então procurar só no
texto não basta: este script decodifica, troca e recodifica. O que é trocado:
  - GUIDs (IDs de célula, de comando e de execução)  -> 00000000-0000-0000-0000-000000000000
  - ID numérico do workspace (orgId)                 -> 0
  - host do workspace, e-mail da conta e parte local -> placeholders
Os valores reais são lidos do `az` em tempo de execução e ficam só em memória. Ao final, confere que nada sobrou.
"""
from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ZERO = "00000000-0000-0000-0000-000000000000"
MODELO = re.compile(r"(__DATABRICKS_NOTEBOOK_MODEL = ')([^']+)(')")


def az(*a: str) -> str:
    exe = shutil.which("az") or shutil.which("az.cmd") or "az"
    return subprocess.run([exe, *a], check=True, capture_output=True, text=True).stdout.strip()


def contexto() -> dict:
    host = az("databricks", "workspace", "show", "-g", "rg-dio-dbx-dev-brs-003", "-n", "dbw-dio-dbx-dev-brs-003",
              "--query", "workspaceUrl", "-o", "tsv")
    email = az("account", "show", "--query", "user.name", "-o", "tsv")
    return {"host": host, "wsid": host.split("-")[1].split(".")[0], "email": email, "local": email.split("@")[0]}


def limpar_texto(t: str, c: dict) -> str:
    t = t.replace(c["host"], "adb-<id>.<n>.azuredatabricks.net").replace(c["email"], "usuario@****")
    t = re.sub(re.escape(c["local"]), "usuario", t, flags=re.I)
    t = re.sub(rf"(?<!\d){c['wsid']}(?!\d)", "0", t)
    return GUID.sub(ZERO, t)


def limpar_html(s: str, c: dict) -> str:
    def troca(m: re.Match) -> str:
        bruto = urllib.parse.unquote(base64.b64decode(m.group(2)).decode("utf-8"))
        novo = base64.b64encode(urllib.parse.quote(limpar_texto(bruto, c), safe="~()*!.'").encode()).decode()
        return m.group(1) + novo + m.group(3)
    return limpar_texto(MODELO.sub(troca, s), c)


def sobrou(s: str, c: dict) -> list[str]:
    alvo = s
    for m in MODELO.finditer(s):
        alvo += urllib.parse.unquote(base64.b64decode(m.group(2)).decode("utf-8", "replace"))
    achados = []
    if GUID.search(alvo.replace(ZERO, "")):
        achados.append("GUID")
    for k in ("host", "email"):
        if c[k].lower() in alvo.lower():
            achados.append(k)
    if re.search(rf"(?<!\d){c['wsid']}(?!\d)", alvo):
        achados.append("wsid")
    return achados


def main() -> int:
    c = contexto()
    ok = True
    for f in sorted((RAIZ / "exports").rglob("*")):
        if f.suffix not in (".html", ".ipynb"):
            continue
        s = f.read_text(encoding="utf-8")
        s = limpar_html(s, c) if f.suffix == ".html" else limpar_texto(s, c)
        if f.suffix == ".ipynb":
            json.loads(s)  # continua JSON válido
        f.write_text(s, encoding="utf-8", newline="\n")
        resto = sobrou(s, c)
        ok &= not resto
        print(f"{f.relative_to(RAIZ)}: {'OK' if not resto else 'SOBROU ' + ', '.join(resto)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
