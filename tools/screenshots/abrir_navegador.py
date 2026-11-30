"""Abre o Chromium do Playwright com o perfil isolado da série (fora do repo) numa URL e espera você fechar.

Uso: tools/.venv/Scripts/python.exe tools/screenshots/abrir_navegador.py https://dev.azure.com/

Serve para as ações que são suas (login, criar a organização do Azure DevOps, aprovar algo no portal).
O script não digita, não lê e não grava senha, cookie ou token: só abre a janela e espera.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PROFILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "dio-azure-playwright" / "chromium"


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "https://portal.azure.com/"
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(PROFILE), headless=False, locale="pt-BR",
                                                    viewport={"width": 1600, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(url, wait_until="domcontentloaded")
        print(f"[navegador] Aberto em {url}. Use a conta pessoal (Outlook). Feche a janela quando terminar.", flush=True)
        try:
            while ctx.pages:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        try:
            ctx.close()
        except Exception:  # noqa: BLE001 - janela já fechada
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
