"""Conecta no Chromium aberto por navegador_cdp.py e executa um passo de automação na aba ativa.

Uso:
  cdp.py goto <url>                 navega e espera carregar
  cdp.py shot <arquivo.png>         screenshot da aba (para eu ver a tela; não é print do README)
  cdp.py text                       imprime o texto visível (primeiros 4000 caracteres)
  cdp.py click "<texto>"            clica no primeiro elemento visível com esse texto
  cdp.py fill "<seletor>" "<valor>" preenche um campo
  cdp.py py "<código>"              executa código Python com `page` e `ctx` (passos específicos)

Nunca digita senha nem lê cookies/tokens. Login é sempre do usuário.
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import sync_playwright

PORTA = int(os.environ.get("CDP_PORT", "9333"))


def aba(ctx):
    pags = [p for p in ctx.pages if not p.url.startswith("devtools://")]
    return pags[-1] if pags else ctx.new_page()


def main() -> int:
    cmd, args = sys.argv[1], sys.argv[2:]
    with sync_playwright() as pw:
        br = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORTA}")
        ctx = br.contexts[0]
        page = aba(ctx)
        page.bring_to_front()
        if cmd == "goto":
            page.goto(args[0], wait_until="domcontentloaded", timeout=60000)
            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:  # noqa: BLE001 - SPAs nunca ficam ociosas
                pass
        elif cmd == "shot":
            page.screenshot(path=args[0])
        elif cmd == "text":
            print(page.inner_text("body")[:4000])
        elif cmd == "click":
            page.get_by_text(args[0], exact=False).locator("visible=true").first.click(timeout=15000)
        elif cmd == "fill":
            page.fill(args[0], args[1], timeout=15000)
        elif cmd == "py":
            exec(args[0], {"page": page, "ctx": ctx, "br": br})  # noqa: S102 - passos locais escritos por mim
        print(f"[cdp] {cmd} ok | {page.url[:120]} | {page.title()[:80]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
