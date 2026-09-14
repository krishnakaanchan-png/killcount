# Security And Responsible AI

TestGuard is a developer evaluation prototype, not a security certification or a correctness proof.
Do not use it as the sole approval mechanism for safety-critical or production changes.

## Trust Boundaries

The default runner executes candidate tests in non-root Docker containers based on a Microsoft
Container Registry Python image. Containers have no network, dropped Linux capabilities,
`no-new-privileges`, read-only source input and root filesystems, bounded temporary storage,
CPU/memory/process limits, and a wall-clock timeout. Only the candidate module and suite are mounted.
Model credentials, the repository, Docker sockets, and cloud credentials are not mounted.

Docker shares a kernel and is not a hardened multi-tenant boundary. For hostile third-party submissions,
run the controller and workers on disposable dedicated VMs with platform-level network restrictions.
The pytest interpreter and its reports can be manipulated by deliberately adversarial test code;
do not represent this harness as a tamper-proof oracle against a malicious author. Review artifacts
and run on trusted dedicated infrastructure before using them for a consequential decision.

`--runner local --allow-local` is an explicit trusted-code escape hatch. Sanitizing environment variables
does not prevent that process from accessing local files or network resources. CI refuses to accept
local execution as a passing evidence gate. Never enable it in the web app or MCP server.

## Evaluation Integrity

- Tests must pass twice on the original module. Fully skipped suites are not valid.
- Only repeatable pytest test failures count as detected mutations. Collection failures, timeouts,
  broken workers, and infrastructure errors are inconclusive, not detected faults.
- Reviewed requirements and corrected variants must satisfy their executable contract checks. A
  model-generated claim or a docstring alone is not an approved specification.
- A failing suspected-defect test is retained separately from the passing characterization suite.
- Finalization freezes the chosen suite before held-out evaluation. Copilot tools expose only feedback
  and provide no review approval or finalization methods.
- Local hashes and an event hash chain detect accidental drift. They are not signatures, and a host
  administrator can rewrite them. Trusted artifact storage, protected CI and Azure RBAC are separate controls.
- The host filesystem is not hidden from an agent with terminal/file tools. For meaningful held-out
  evaluation, keep final cases and the final service in a separate protected CI environment inaccessible
  to the generation agent. Starting another run does not make previously exposed cases unseen again.

## Data And Microsoft Services

Generation uploads the selected source and approved prompt context to the configured Azure OpenAI
deployment only after an explicit `--allow-code-upload` flag. Use an organization-approved resource,
region, model and data-handling policy. There is no third-party endpoint fallback.

Microsoft Entra ID is the default. Azure OpenAI needs its data-plane role; publishing evidence needs
Storage Blob Data Contributor; the evaluator service only needs Storage Blob Data Reader. Never store
secrets in source, project manifests, traces or chat. `.env` is ignored by git and excluded from Docker builds.

Evidence publishing requires `--allow-evidence-upload` because bundles contain source, tests, requirements,
and execution output. Restrict access and retention accordingly. The Blob writer never overwrites a run.
The supplied template disables public blob access and shared-key authentication, enables TLS and versioning,
and uses managed identity. Private networking and organizational Azure Policy/SFI controls still require
deployment-specific review. No infrastructure is automatically provisioned by the local application.

The Foundry-facing service exposes finalized metrics only. It does not execute uploaded code. Microsoft
Entra audience, issuer, expiry, signature and `TestGuard.Evaluate` application role are checked. A separately
configured 32+ character development bearer token is available for local integration tests only.

Azure Monitor export is opt-in with `TESTGUARD_ENABLE_TELEMETRY=1`. Only numeric outcomes, run ID,
execution mode and decision are exported. Prompts, source, assertions, requirements and reviewer identities
are excluded. Raw traces remain local unless you explicitly publish evidence.

## Review App And CI

The review workspace binds to loopback, restricts Host headers and cross-origin writes, requires a local
session token for writes, and renders evidence as text rather than HTML. Do not expose this local app on
a shared network. The cloud evaluator is a separate application with separate authentication.

The included GitHub and Azure pipelines run regression and sandbox tests without cloud credentials.
Do not introduce `pull_request_target` workflows that execute untrusted PR code with privileged tokens.
In customer repositories, pin the TestGuard action to a reviewed commit and protect the reference
contracts and policy configuration independently from the candidate PR. A PR must not be able to approve
its own reference fix, replace the evaluator, or lower the threshold used to approve itself.

## Responsible Claims

Unsuccessful witness search does not prove equivalence. Passing two executions does not prove absence
of flakes. A mutation sample does not represent all possible bugs. No approved fix/refactor means change
acceptance is unmeasured, not perfect. Customer value and time savings must be measured with actual
reviewers and an appropriate baseline. Demo reviews must not be represented as customer adoption.