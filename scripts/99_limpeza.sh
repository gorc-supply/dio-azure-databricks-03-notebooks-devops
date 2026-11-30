#!/usr/bin/env bash
# Faxina do Desafio 3 (mesmo dia). Rode só depois de: prints verificados, exports no repositório e push nos remotes.
#
#   bash scripts/99_limpeza.sh azure      # cluster desligado, grupo de recursos apagado (o grupo gerenciado vai junto),
#                                         # orçamentos órfãos 001/002/003 apagados; o da assinatura (000) fica
#   bash scripts/99_limpeza.sh devops     # pipeline desabilitado e policy da main desligada (organização e projeto ficam)
#   bash scripts/99_limpeza.sh conferir   # o que sobrou (grava evidencias/11-limpeza.txt)
#
# O agente self-hosted é removido à parte, no PowerShell:
#   powershell -File scripts/agente/instalar-agente.ps1 -OrgUrl https://dev.azure.com/<org> -Remover
source "$(dirname "$0")/_common.sh"
guard_subscription

case "${1:-}" in
  azure)
    bash "$REPO_ROOT/scripts/04_databricks.sh" parar || true
    log "Apagando $RG (e $MANAGED_RG, que o Databricks remove junto com o workspace)"
    az group delete -n "$RG" --yes
    for b in budget-dio-dbx-dev-brs-001 budget-dio-dbx-dev-brs-002 budget-dio-dbx-dev-brs-003; do
      rg="rg-${b#budget-}"
      MSYS_NO_PATHCONV=1 az consumption budget delete --budget-name "$b" --resource-group "$rg" 2>/dev/null \
        && log "Orçamento órfão $b apagado" || log "Orçamento $b já não existe"
    done
    ;;
  devops)
    "$PY" "$REPO_ROOT/tools/azdo.py" desligar
    "$PY" "$REPO_ROOT/tools/azdo.py" policy-desligar
    ;;
  conferir)
    {
      echo "# Conferência da limpeza ($(date -u +%FT%TZ))"
      echo "grupo $RG: $(az group exists -n "$RG")"
      echo "grupo $MANAGED_RG: $(az group exists -n "$MANAGED_RG")"
      echo "orçamentos na assinatura:"
      MSYS_NO_PATHCONV=1 az consumption budget list --query "[].name" -o tsv | sed 's/^/  /'
      echo "pipeline e policy:"
      "$PY" "$REPO_ROOT/tools/azdo.py" status | sed 's/^/  /'
    } | tee "$EVID/11-limpeza.txt"
    ;;
  *) sed -n '2,11p' "$0"; exit 1 ;;
esac
