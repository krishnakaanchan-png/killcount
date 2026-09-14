# TestGuard Changelog

## 0.2.0

- Rebranded the product and added a portable restricted-container evaluation path.
- Added reviewed contract evidence, correct-change compatibility, held-out finalization,
  immutable reports, bounded Copilot MCP tools and Azure-only generation.
- Added the local evidence-review UI, historical-pair importer, repeated comparisons,
  PR gates, pilot observations, Azure Blob/Foundry/Monitor integrations and Bicep deployment.
- Added a two-minute Microsoft Speech video build with explicit provenance disclosures.
- Preserved the original experiment data and retired its non-Microsoft generation commands.

## Historical Experiment

The changelog lives in the README, in the section titled **Improvement
changelog**, so that it sits directly beneath the results it refers to and the
numbers cannot drift between two copies.

→ [README.md, Improvement changelog](README.md#improvement-changelog)

It covers the baseline, four iterations including two that were rejected, and
the final configuration. Every row is measured against the same 666 frozen
faults across the same 12 modules. `make verify` re-checks those numbers against
the recorded run data.
