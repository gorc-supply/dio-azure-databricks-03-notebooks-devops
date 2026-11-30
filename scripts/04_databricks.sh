#!/usr/bin/env bash
# Fase 4: Unity Catalog (schema + volume), importação por CLI, cluster Single Node e controle do tempo ligado.
# Autenticação: perfil local "dio03" da Databricks CLI com auth_type = azure-cli (Entra, sem PAT).
#
# Uso:
#   bash scripts/04_databricks.sh uc            # schema almoxarifado + volume arquivos (idempotente)
#   bash scripts/04_databricks.sh upload <arq>  # importa data/out/<arq> no volume via CLI (databricks fs cp)
#   bash scripts/04_databricks.sh volume        # lista o que há no volume
#   bash scripts/04_databricks.sh cluster       # cria (ou liga) o cluster Single Node e espera RUNNING
#   bash scripts/04_databricks.sh parar         # desliga o cluster (o que não está ligado não gasta)
#   bash scripts/04_databricks.sh uptime        # recalcula evidencias/cluster-uptime.md a partir dos eventos
source "$(dirname "$0")/_common.sh"
PERFIL="${DATABRICKS_PROFILE:-dio03}"
DBX="${DATABRICKS_CLI:-$(command -v databricks || echo "$LOCALAPPDATA/Microsoft/WinGet/Packages/Databricks.DatabricksCLI_Microsoft.Winget.Source_8wekyb3d8bbwe/databricks.exe")}"
db() { "$DBX" -p "$PERFIL" "$@"; }

SCHEMA="${DATABRICKS_SCHEMA:-almoxarifado}"
VOLUME="${DATABRICKS_VOLUME:-arquivos}"
CLUSTER_NAME="cl-dio-dbx-dev-${SEQ}-single"
NODE_TYPE="${NODE_TYPE:-Standard_D4ds_v4}"

catalogo() {
  if [[ -n "${DATABRICKS_CATALOG:-}" ]]; then echo "$DATABRICKS_CATALOG"; return; fi
  db catalogs list -o json | "$PY" -c "
import sys, json
cs = [c['name'] for c in json.load(sys.stdin) if c.get('catalog_type') == 'MANAGED_CATALOG']
alvo = [c for c in cs if 'dio_dbx' in c] or cs
print(alvo[0])"
}

cluster_id() {
  db clusters list -o json | "$PY" -c "
import sys, json
d = json.load(sys.stdin); d = d.get('clusters', d) if isinstance(d, dict) else d
print(next((c['cluster_id'] for c in d if c['cluster_name'] == '$CLUSTER_NAME'), ''))"
}

lts_runtime() {
  db clusters spark-versions -o json | "$PY" -c "
import sys, json, re
vs = [v for v in json.load(sys.stdin)['versions'] if 'LTS' in v['name'] and not re.search(r'(ML|GPU|Photon|Beta|aarch64)', v['name'] + v['key'])]
vs.sort(key=lambda v: [int(x) for x in re.findall(r'\d+', v['key'])[:2]], reverse=True)
print(vs[0]['key'])"
}

case "${1:-}" in
  uc)
    CAT=$(catalogo); log "Catálogo: $CAT"
    db schemas get "$CAT.$SCHEMA" >/dev/null 2>&1 || db schemas create "$SCHEMA" "$CAT" --comment "ERP fictício do almoxarifado (Desafio 3, dados sintéticos)" -o json >/dev/null
    db volumes read "$CAT.$SCHEMA.$VOLUME" >/dev/null 2>&1 || db volumes create "$CAT" "$SCHEMA" "$VOLUME" MANAGED --comment "Arquivos .txt importados (layout bronze do Desafio 2)" -o json >/dev/null
    MSYS_NO_PATHCONV=1 db fs mkdir "dbfs:/Volumes/$CAT/$SCHEMA/$VOLUME/bronze"
    { echo "catalogo=$CAT"; echo "schema=$CAT.$SCHEMA"; echo "volume=/Volumes/$CAT/$SCHEMA/$VOLUME"; } | tee "$EVID/04-unity-catalog.txt"
    ;;
  upload)
    CAT=$(catalogo); ARQ="${2:?informe o arquivo de data/out}"
    log "databricks fs cp data/out/$ARQ -> /Volumes/$CAT/$SCHEMA/$VOLUME/bronze/$ARQ"
    # caminho local relativo: com MSYS_NO_PATHCONV o Git Bash não converteria /c/... para C:\...
    cd "$REPO_ROOT"
    MSYS_NO_PATHCONV=1 db fs cp "data/out/$ARQ" "dbfs:/Volumes/$CAT/$SCHEMA/$VOLUME/bronze/$ARQ" --overwrite
    echo "$(date -u +%FT%TZ) databricks fs cp data/out/$ARQ dbfs:/Volumes/<catalogo>/$SCHEMA/$VOLUME/bronze/$ARQ --overwrite" >> "$EVID/04-importacao-cli.txt"
    ;;
  volume)
    CAT=$(catalogo)
    MSYS_NO_PATHCONV=1 db fs ls "dbfs:/Volumes/$CAT/$SCHEMA/$VOLUME/bronze" -l | sed "s/$CAT/<catalogo>/g" | tee "$EVID/04-volume.txt"
    ;;
  cluster)
    ID=$(cluster_id)
    if [[ -z "$ID" ]]; then
      RUNTIME="${SPARK_VERSION:-$(lts_runtime)}"; EU=$(db current-user me -o json | "$PY" -c "import sys,json; print(json.load(sys.stdin)['userName'])")
      log "Criando $CLUSTER_NAME ($NODE_TYPE, $RUNTIME, Single Node, auto-terminação 10 min)"
      cat > "$EVID/raw/cluster.json" <<EOF
{
  "cluster_name": "$CLUSTER_NAME",
  "spark_version": "$RUNTIME",
  "node_type_id": "$NODE_TYPE",
  "num_workers": 0,
  "autotermination_minutes": 10,
  "data_security_mode": "SINGLE_USER",
  "single_user_name": "$EU",
  "runtime_engine": "STANDARD",
  "spark_conf": { "spark.databricks.cluster.profile": "singleNode", "spark.master": "local[*, 4]" },
  "custom_tags": { "ResourceClass": "SingleNode", "desafio": "03", "projeto": "dio-azure-databricks" },
  "azure_attributes": { "availability": "ON_DEMAND_AZURE", "first_on_demand": 1 }
}
EOF
      db clusters create --json @"$EVID/raw/cluster.json" --timeout 30m -o json >/dev/null
      ID=$(cluster_id)
    else
      ESTADO=$(db clusters get "$ID" -o json | "$PY" -c "import sys,json; print(json.load(sys.stdin)['state'])")
      if [[ "$ESTADO" != RUNNING ]]; then log "Ligando $CLUSTER_NAME (estava $ESTADO)"; db clusters start "$ID" --timeout 30m >/dev/null; fi
    fi
    db clusters get "$ID" -o json | "$PY" -c "
import sys, json; c = json.load(sys.stdin)
print(json.dumps({k: c.get(k) for k in ['cluster_name','state','spark_version','node_type_id','num_workers','autotermination_minutes','data_security_mode','runtime_engine','spark_conf','custom_tags']}, indent=2, ensure_ascii=False))" \
      | sanitize | tee "$EVID/04-cluster.json"
    ;;
  parar)
    ID=$(cluster_id); [[ -n "$ID" ]] && db clusters delete "$ID" --timeout 20m >/dev/null 2>&1 || true
    log "Cluster $CLUSTER_NAME desligado (clusters delete = terminate; a definição continua para religar)"
    ;;
  uptime)
    ID=$(cluster_id)
    db clusters events "$ID" -o json > "$EVID/raw/cluster-events.raw.json"
    "$PY" "$REPO_ROOT/tools/uptime.py" "$EVID/raw/cluster-events.raw.json" "$EVID/cluster-uptime.md"
    ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
