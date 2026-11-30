"""Calcula o tempo de cluster ligado a partir dos eventos do Databricks e grava evidencias/cluster-uptime.md.

Uso: python tools/uptime.py <eventos-cluster.json> <saida.md> [execucoes-job.json]

- eventos: saída de `databricks clusters events <id> -o json` (cluster interativo)
- execucoes-job (opcional): saída de `databricks jobs list-runs --job-id <id> -o json` (job cluster do bundle)

Conta do pedido de criação/início (CREATING, STARTING, RESTARTING) até o TERMINATED: é o intervalo em que a VM
existe e é cobrada, mesmo antes de o Spark ficar pronto. Teto do desafio: 120 minutos somando tudo.
"""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

INICIO = {"CREATING", "STARTING", "RESTARTING"}
FIM = {"TERMINATING", "TERMINATED"}  # nem sempre o TERMINATED aparece; o TERMINATING marca o fim pedido
TETO_MIN = 120


def _ts(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=UTC)


def intervalos_cluster(eventos: list[dict]) -> list[tuple[datetime, datetime | None, str]]:
    eventos = sorted(eventos, key=lambda e: e["timestamp"])
    saida, aberto = [], None
    for e in eventos:
        if e["type"] in INICIO and aberto is None:
            aberto = _ts(e["timestamp"])
        elif e["type"] in FIM and aberto is not None:
            motivo = (e.get("details", {}).get("reason", {}) or {}).get("code", "")
            saida.append((aberto, _ts(e["timestamp"]), motivo))
            aberto = None
    if aberto is not None:
        saida.append((aberto, None, "ainda ligado"))
    return saida


def intervalos_job(runs: list[dict]) -> list[tuple[datetime, datetime | None, str]]:
    saida = []
    for r in runs:
        ini = r.get("start_time")
        fim = r.get("end_time") or None
        estado = (r.get("state") or {}).get("result_state") or (r.get("status") or {}).get("state", "")
        if ini:
            saida.append((_ts(ini), _ts(fim) if fim else None, f"job run {r.get('run_id')} {estado}"))
    return saida


def minutos(a: datetime, b: datetime | None) -> float:
    return ((b or datetime.now(tz=UTC)) - a).total_seconds() / 60


def main() -> int:
    eventos = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    eventos = eventos.get("events", eventos) if isinstance(eventos, dict) else eventos
    linhas = [("interativo", *i) for i in intervalos_cluster(eventos)]
    if len(sys.argv) > 3 and Path(sys.argv[3]).exists():
        runs = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        runs = runs.get("runs", runs) if isinstance(runs, dict) else runs
        linhas += [("job cluster", *i) for i in intervalos_job(runs)]
    linhas.sort(key=lambda x: x[1])
    total = sum(minutos(a, b) for _, a, b, _ in linhas)
    md = ["# Tempo de cluster ligado", "",
          f"Teto do desafio: **{TETO_MIN} min** somando cluster interativo e job cluster. "
          "Fonte: eventos do cluster (`databricks clusters events`) e execuções do job (`databricks jobs list-runs`). "
          "Horários em UTC. Conta do pedido de início (CREATING/STARTING) até o TERMINATING/TERMINATED.", "",
          "| # | Compute | Ligou (UTC) | Desligou (UTC) | Minutos | Observação |", "|---|---|---|---|---|---|"]
    for n, (tipo, a, b, obs) in enumerate(linhas, 1):
        md.append(f"| {n} | {tipo} | {a:%d/%m %H:%M} | {b:%d/%m %H:%M} | {minutos(a, b):.1f} | {obs} |" if b else
                  f"| {n} | {tipo} | {a:%d/%m %H:%M} | — | {minutos(a, b):.1f} | {obs} |")
    md += ["", f"**Total: {total:.1f} min de {TETO_MIN} min ({100 * total / TETO_MIN:.0f}% do teto).**", ""]
    Path(sys.argv[2]).write_text("\n".join(md), encoding="utf-8")
    print(f"Total {total:.1f} min de {TETO_MIN} ({len(linhas)} intervalos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
