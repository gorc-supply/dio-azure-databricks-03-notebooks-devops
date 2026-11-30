#!/usr/bin/env bash
# Fase 3: grupo de recursos com tags + workspace Databricks (tier trial) + budget do grupo, via Bicep.
# Uso: bash scripts/02_infra.sh [validate|whatif|deploy]   (padrão: os três, nessa ordem)
source "$(dirname "$0")/_common.sh"
guard_subscription
MODO="${1:-all}"
BICEP="$REPO_ROOT/infra/bicep/main.bicep"
PARAMS="$REPO_ROOT/infra/bicep/main.parameters.local.json"

# Parâmetros reais só no arquivo local (ignorado): e-mail lido em tempo de execução.
EMAIL=$(az account show --query user.name -o tsv)
INICIO_MES="$(date +%Y-%m)-01"
TAGS_JSON=$(printf '{"projeto":"dio-azure-databricks","ambiente":"%s","dono":"%s","centro-de-custo":"%s","desafio":"%s","criado-via":"bicep","expira-em":"%s"}' \
  "$AMBIENTE" "$TAG_DONO" "$TAG_CENTRO_CUSTO" "$TAG_DESAFIO" "$TAG_EXPIRA_EM")
cat > "$PARAMS" <<EOF
{
  "\$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
  "contentVersion": "1.0.0.0",
  "parameters": {
    "workspaceName": { "value": "$WORKSPACE" },
    "pricingTier": { "value": "${PRICING_TIER:-trial}" },
    "enableNoPublicIp": { "value": ${ENABLE_NO_PUBLIC_IP:-false} },
    "budgetAmount": { "value": $BUDGET_RG_VALOR },
    "budgetStartDate": { "value": "$INICIO_MES" },
    "alertEmail": { "value": "$EMAIL" },
    "tags": { "value": $TAGS_JSON }
  }
}
EOF

log "Grupo $RG em $LOCATION com tags"
# shellcheck disable=SC2046
az group create -n "$RG" -l "$LOCATION" --tags $(tags_args) -o none

if [[ "$MODO" == all || "$MODO" == validate ]]; then
  log "validate"
  az deployment group validate -g "$RG" -f "$BICEP" -p @"$PARAMS" --query "properties.provisioningState" -o tsv \
    | tee "$EVID/03-validate.txt"
fi
if [[ "$MODO" == all || "$MODO" == whatif ]]; then
  log "what-if"
  az deployment group what-if -g "$RG" -f "$BICEP" -p @"$PARAMS" --no-pretty-print -o json \
    | "$PY" -c "import sys,json; d=json.load(sys.stdin); [print(c['changeType'], c['resourceId'].split('/providers/')[-1]) for c in d['changes']]" \
    | sanitize | tee "$EVID/03-what-if.txt"
fi
if [[ "$MODO" == all || "$MODO" == deploy ]]; then
  log "deploy (o workspace leva alguns minutos)"
  az deployment group create -g "$RG" -n "desafio03-infra" -f "$BICEP" -p @"$PARAMS" \
    --query "{estado:properties.provisioningState, saidas:properties.outputs}" -o json | sanitize | tee "$EVID/03-deploy.json"
  az databricks workspace show -g "$RG" -n "$WORKSPACE" \
    --query "{nome:name, regiao:location, sku:sku.name, estado:provisioningState, grupoGerenciado:managedResourceGroupId, semIpPublico:parameters.enableNoPublicIp.value, tags:tags}" -o json \
    | sanitize | sed -E 's#/subscriptions/[^/]+#/subscriptions/<sub>#' | tee "$EVID/03-workspace.json"
  log "Recursos no grupo gerenciado (conferir: sem NAT gateway)"
  az resource list -g "$MANAGED_RG" --query "[].{tipo:type, nome:name}" -o table | tee "$EVID/03-grupo-gerenciado.txt"
fi
