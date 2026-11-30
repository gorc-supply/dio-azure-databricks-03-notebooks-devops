#!/usr/bin/env bash
# Variáveis e travas comuns aos scripts do Desafio 3 (Git Bash no Windows ou Azure Cloud Shell).
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a

EXPECTED_SUBSCRIPTION="${EXPECTED_SUBSCRIPTION:-Azure subscription 1}"
PROJETO="${PROJETO:-dio-dbx}"; AMBIENTE="${AMBIENTE:-dev}"
LOCATION="${LOCATION:-brazilsouth}"; REGIAO_CODIGO="${REGIAO_CODIGO:-brs}"; SEQ="${SEQ:-003}"
TAG_DONO="${TAG_DONO:-gorc-supply}"; TAG_CENTRO_CUSTO="${TAG_CENTRO_CUSTO:-cc-estudos-dados}"
TAG_DESAFIO="${TAG_DESAFIO:-03}"; TAG_EXPIRA_EM="${TAG_EXPIRA_EM:-$(date +%Y-%m-%d)}"
BUDGET_RG_VALOR="${BUDGET_RG_VALOR:-30}"

SUFIXO="${PROJETO}-${AMBIENTE}-${REGIAO_CODIGO}-${SEQ}"
RG="rg-${SUFIXO}"
WORKSPACE="dbw-${SUFIXO}"
MANAGED_RG="rg-${SUFIXO}-dbw-managed"
BUDGET="budget-${SUFIXO}"
EVID="$REPO_ROOT/evidencias"; mkdir -p "$EVID" "$EVID/raw"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

# Trava: só roda na assinatura de avaliação esperada e habilitada.
guard_subscription() {
  local name state
  name=$(az account show --query name -o tsv); state=$(az account show --query state -o tsv)
  if [[ "$name" != "$EXPECTED_SUBSCRIPTION" || "$state" != "Enabled" ]]; then
    echo "Assinatura ativa ('$name', $state) não é a '$EXPECTED_SUBSCRIPTION' habilitada. Abortando." >&2; exit 1
  fi
}

tags_args() {
  echo "projeto=dio-azure-databricks ambiente=${AMBIENTE} dono=${TAG_DONO} centro-de-custo=${TAG_CENTRO_CUSTO} desafio=${TAG_DESAFIO} criado-via=bicep expira-em=${TAG_EXPIRA_EM}"
}

# Remove GUIDs, e-mails e a URL do workspace de qualquer texto antes de gravar evidência versionada.
sanitize() {
  sed -E -e 's/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx/g' \
         -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/usuario@****/g' \
         -e 's/adb-[0-9]+\.[0-9]+\.azuredatabricks\.net/adb-<id>.<n>.azuredatabricks.net/g' \
         -e 's/[A-Za-z0-9-]+\.onmicrosoft\.com/********.onmicrosoft.com/g'
}

# Python: o "python" do PATH no Windows é o alias da Microsoft Store; prefere o venv do projeto.
if [[ -x "$REPO_ROOT/tools/.venv/Scripts/python.exe" ]]; then PY="$REPO_ROOT/tools/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null; then PY=python3; else PY=python; fi
