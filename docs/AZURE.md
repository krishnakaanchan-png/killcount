# Microsoft Azure Integration

The implementation routes generation to Azure OpenAI, integrates with GitHub Copilot through MCP,
publishes evidence to private Azure Blob Storage, and exposes endpoint-based evaluators for Microsoft
Foundry. Foundry custom endpoint evaluators are a preview feature; confirm availability and authentication
support in your project before registration. No cloud resources or deployments are created automatically.

## Azure OpenAI

Install `python -m pip install -e ".[azure]"`. Use an approved resource and a model deployment supporting
Chat Completions and tool calling. The SDK's `model` parameter takes the Azure deployment name.

Set `AZURE_OPENAI_ENDPOINT=https://RESOURCE.openai.azure.com` and `AZURE_OPENAI_DEPLOYMENT=DEPLOYMENT`.
Authenticate with Microsoft Entra using `az login` locally or managed identity in Azure. Grant the identity
the appropriate Azure OpenAI data-plane role, such as Cognitive Services OpenAI User. Keys may be placed in
the untracked `AZURE_OPENAI_API_KEY` environment variable only when your development policy permits it.

```powershell
python -m testguard doctor
python -m testguard doctor --probe
python -m testguard generate testguard.demo.json --allow-code-upload
```

Reasoning parameters are omitted unless `TESTGUARD_REASONING_EFFORT` is explicitly configured for a
compatible deployment. Token pricing is unknown unless input/output/cache rates are configured. Runs never
reuse the historical Claude pricing. Regional availability and quota must be checked by the resource owner.

## Evidence Storage

Create a private `evidence` blob container. Set `TESTGUARD_STORAGE_ACCOUNT_URL` to the account's HTTPS
endpoint and optionally `TESTGUARD_STORAGE_CONTAINER`. Grant the publishing identity Storage Blob Data
Contributor. Publication includes source and test code, so it requires explicit consent:

```powershell
python -m testguard publish RUN_ID --allow-evidence-upload
```

The publisher never overwrites an existing run. Bundles bind frozen source, suite and report hashes.
Hash validation detects drift, while Azure access controls determine who is trusted to publish evidence.
Configure retention and private networking in accordance with organizational policy.

## Foundry Endpoint Adapter

Three endpoints return the official endpoint-evaluator response shape:

- `/evaluators/fault_detection`: held-out detection; inconclusive outcomes yield no score.
- `/evaluators/approved_change_acceptance`: independently reviewed fixes/refactors accepted; missing evidence yields no score.
- `/evaluators/policy`: conjunction of the policy requirements, not an averaged quality score.

Requests include `data.item.run_id`, `suite_hash` and `case_hash`. The adapter verifies all three against
previously finalized evidence; it does not trust a client-provided score or execute source supplied by HTTP.
Use `infra/foundry-evaluators.json` as an integration descriptor when registering your endpoint evaluators
in Foundry. It is not an automatically applied registration file.

For cloud authentication, register an Entra API application, define the `TestGuard.Evaluate` application
role, and assign it to the authorized calling identity. Configure `TESTGUARD_ENTRA_TENANT_ID` and
`TESTGUARD_ENTRA_AUDIENCE`. The service validates RS256 signatures, tenant issuer, audience, expiry and role.
Use v2 access tokens for this API. The application registration and caller-role assignment are tenant
administrator actions, not something this repository performs on your behalf.

## Container Apps Deployment

Use an existing private Azure Container Registry in the resource group. Build `infra/evaluator.Dockerfile`
on an approved build agent with package-feed access, push an immutable image digest to ACR, and validate:

```powershell
az bicep build --file infra/main.bicep --outfile .build/main.json
az deployment group what-if --resource-group RESOURCE_GROUP --template-file infra/main.bicep --parameters evaluatorImage=REGISTRY.azurecr.io/testguard-evaluator@sha256:DIGEST registryName=REGISTRY entraAudience=API_APPLICATION_ID
```

Review the plan and cost before running `az deployment group create` with the same arguments. The template
creates private Blob storage, a managed Container Apps environment, an HTTPS evaluator, image-pull managed
identity and blob-reader permissions. It does not deploy a model, create the ACR, register an Entra API or
register Foundry evaluators. Public HTTPS ingress is authenticated by the application; private endpoints,
WAF, network segmentation, audit retention and tenant policies require deployment-specific review.

The cloud service reads finalized evidence using managed identity. It contains no Docker socket or remote
code-execution endpoint. Test execution stays on the isolated local/CI worker; a future hosted worker should
use dedicated disposable VMs or an equivalently reviewed isolation boundary.

## Azure Monitor

Set `TESTGUARD_ENABLE_TELEMETRY=1` and `APPLICATIONINSIGHTS_CONNECTION_STRING` to opt in. Only run ID,
decision, validity, isolation status and numeric counts are exported through OpenTelemetry. No source,
prompts, requirements, reviewer names or raw test output are attached. Upload permission and retention
remain the operator's responsibility.

## References

- [Azure OpenAI endpoint and Entra authentication](https://learn.microsoft.com/azure/foundry-classic/openai/how-to/switching-endpoints)
- [Foundry custom evaluators](https://learn.microsoft.com/azure/foundry/concepts/evaluation-evaluators/custom-evaluators)
- [Container Apps managed identities](https://learn.microsoft.com/azure/container-apps/managed-identity)
- [Azure Blob SDK with Entra credentials](https://learn.microsoft.com/azure/developer/python/sdk/examples/azure-sdk-example-storage-use)