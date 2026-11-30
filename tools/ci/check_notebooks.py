"""Checa se os notebooks em formato fonte do Databricks são válidos (roda no CI, sem cluster).

O que confere em cada notebooks/*.py:
1. a primeira linha é "# Databricks notebook source" (senão o Databricks importa como arquivo comum);
2. o nome segue o padrão NN_nome.py (organização por número);
3. o Python de cada célula compila (linhas "# MAGIC" e células %run/%md são ignoradas);
4. todo %run aponta para um notebook que existe;
5. nenhuma célula tem cara de segredo (PAT do Databricks, token, URL real de workspace).

Uso: python tools/ci/check_notebooks.py [pasta]   (padrão: notebooks/)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CABECALHO = "# Databricks notebook source"
SEPARADOR = "# COMMAND ----------"
NOME = re.compile(r"^\d{2}_[a-z0-9_]+\.py$")
SEGREDO = re.compile(r"(dapi[0-9a-f]{32}|adb-\d{6,}\.\d+\.azuredatabricks\.net|password\s*=\s*['\"][^'\"]+['\"]|"
                     r"token\s*=\s*['\"][A-Za-z0-9_\-]{20,}['\"])", re.I)
RUN = re.compile(r"^# MAGIC %run\s+(\S+)")


def checar(arquivo: Path) -> list[str]:
    erros = []
    texto = arquivo.read_text(encoding="utf-8")
    linhas = texto.splitlines()
    if not linhas or linhas[0].strip() != CABECALHO:
        erros.append("primeira linha não é '# Databricks notebook source'")
    if not NOME.match(arquivo.name):
        erros.append("nome fora do padrão NN_nome.py")
    celulas = texto.split(SEPARADOR)
    for i, celula in enumerate(celulas, start=1):
        for linha in celula.splitlines():
            m = RUN.match(linha.strip())
            if m:
                alvo = (arquivo.parent / m.group(1)).resolve()
                if not alvo.with_suffix(".py").exists():
                    erros.append(f"célula {i}: %run aponta para notebook inexistente: {m.group(1)}")
        codigo = "\n".join(linha for linha in celula.splitlines()
                           if not linha.startswith("# MAGIC") and linha.strip() != CABECALHO)
        try:
            compile(codigo, f"{arquivo.name}#celula{i}", "exec")
        except SyntaxError as e:
            erros.append(f"célula {i}: erro de sintaxe na linha {e.lineno}: {e.msg}")
        if SEGREDO.search(celula):
            erros.append(f"célula {i}: parece conter segredo ou URL real de workspace")
    return erros


def main() -> int:
    pasta = Path(sys.argv[1] if len(sys.argv) > 1 else "notebooks")
    arquivos = sorted(pasta.glob("*.py"))
    if not arquivos:
        print(f"Nenhum notebook em {pasta}/")
        return 1
    total = 0
    for arq in arquivos:
        erros = checar(arq)
        total += len(erros)
        print(f"{'OK  ' if not erros else 'ERRO'} {arq.name}")
        for e in erros:
            print(f"     - {e}")
    print(f"{len(arquivos)} notebooks, {total} problema(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
