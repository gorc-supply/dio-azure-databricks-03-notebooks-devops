// Desafio 3: workspace Azure Databricks (tier de avaliação) + budget do grupo.
// Escopo: grupo de recursos (rg-dio-dbx-dev-brs-003), criado antes pelo script com as mesmas tags.
// Validação: az deployment group validate + what-if (scripts/powershell/02_infra.ps1).
// Decisões de custo e rede: docs/decisions/ADR-001-regiao-vm-rede.md

targetScope = 'resourceGroup'

@description('Região do workspace (ADR-001).')
param location string = resourceGroup().location

@description('Nome do workspace (padrão CAF da série: dbw-<projeto>-<ambiente>-<região>-<desafio>).')
param workspaceName string = 'dbw-dio-dbx-dev-brs-003'

@description('Pricing tier. "trial" = Premium com DBUs gratuitas por 14 dias. "premium" é o plano B (ADR-001).')
@allowed([ 'trial', 'premium' ])
param pricingTier string = 'trial'

@description('false = sem secure cluster connectivity: os nós ganham IP público e o Databricks NÃO cria o NAT gateway cobrado por hora no grupo gerenciado (ADR-001).')
param enableNoPublicIp bool = false

@description('Budget do grupo em BRL (moeda de cobrança da conta).')
param budgetAmount int = 30

@description('Primeiro dia do mês corrente (AAAA-MM-01). O script calcula.')
param budgetStartDate string

@description('E-mail dos alertas do budget. Vem do az account show em tempo de execução; só existe no *.parameters.local.json (ignorado).')
@secure()
param alertEmail string

@description('Tags obrigatórias da série (docs/nomenclatura.md).')
param tags object

var managedRgName = 'rg-${substring(workspaceName, 4)}-dbw-managed'
var budgetName = 'budget-${substring(workspaceName, 4)}'

resource workspace 'Microsoft.Databricks/workspaces@2026-01-01' = {
  name: workspaceName
  location: location
  tags: tags
  sku: {
    name: pricingTier
  }
  properties: {
    computeMode: 'Hybrid' // workspace clássico: o desafio pede cluster Single Node e job cluster
    managedResourceGroupId: subscriptionResourceId('Microsoft.Resources/resourceGroups', managedRgName)
    defaultCatalog: {
      initialType: 'UnityCatalog'
    }
    parameters: {
      enableNoPublicIp: {
        value: enableNoPublicIp
      }
      storageAccountSkuName: {
        value: 'Standard_LRS' // DBFS raiz em LRS: laboratório, sem necessidade de geo-redundância
      }
    }
  }
}

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: budgetName
  properties: {
    category: 'Cost'
    amount: budgetAmount
    timeGrain: 'Monthly'
    timePeriod: {
      startDate: budgetStartDate
    }
    notifications: {
      'real-50': {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 50
        thresholdType: 'Actual'
        contactEmails: [ alertEmail ]
      }
      'real-80': {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: [ alertEmail ]
      }
      'real-100': {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Actual'
        contactEmails: [ alertEmail ]
      }
    }
  }
}

output workspaceName string = workspace.name
output managedResourceGroup string = managedRgName
output pricingTier string = workspace.sku.name
output budgetName string = budget.name
