targetScope = 'resourceGroup'

param location string = resourceGroup().location
param namePrefix string = 'testguard'
param evaluatorImage string
param registryName string
param entraAudience string
param entraTenantId string = tenant().tenantId

var suffix = uniqueString(resourceGroup().id)

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${namePrefix}-image-pull'
  location: location
}

resource pullRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, pullIdentity.id, 'acr-pull')
  scope: registry
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'tg${suffix}'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    supportsHttpsTrafficOnly: true
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    defaultToOAuthAuthentication: true
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
  properties: {
    isVersioningEnabled: true
    deleteRetentionPolicy: { enabled: true, days: 14 }
  }
}

resource evidence 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: 'evidence'
  properties: { publicAccess: 'None' }
}

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${namePrefix}-environment'
  location: location
  properties: {}
}

resource evaluator 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${namePrefix}-evaluator'
  location: location
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: { '${pullIdentity.id}': {} }
  }
  dependsOn: [pullRole]
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [{ server: registry.properties.loginServer, identity: pullIdentity.id }]
      ingress: {
        external: true
        targetPort: 8000
        transport: 'http'
        allowInsecure: false
      }
    }
    template: {
      containers: [{
        name: 'evaluator'
        image: evaluatorImage
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'TESTGUARD_STORAGE_ACCOUNT_URL', value: storage.properties.primaryEndpoints.blob }
          { name: 'TESTGUARD_STORAGE_CONTAINER', value: evidence.name }
          { name: 'TESTGUARD_ENTRA_TENANT_ID', value: entraTenantId }
          { name: 'TESTGUARD_ENTRA_AUDIENCE', value: entraAudience }
        ]
        probes: [{
          type: 'Readiness'
          httpGet: { path: '/health', port: 8000, scheme: 'HTTP' }
          periodSeconds: 10
        }]
      }]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

resource reader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(evidence.id, evaluator.id, 'blob-reader')
  scope: evidence
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')
    principalId: evaluator.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output evaluatorUrl string = 'https://${evaluator.properties.configuration.ingress.fqdn}'
output storageAccountUrl string = storage.properties.primaryEndpoints.blob
output evaluatorPrincipalId string = evaluator.identity.principalId