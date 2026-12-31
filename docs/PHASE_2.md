# Phase 2 — 24-Agent Framework

## Delivered

- A versioned JSON catalogue defines 24 specialist roles across six groups.
- The registry loads and validates role definitions, rejects duplicate IDs and unknown fields, and supports capability-based selection.
- Every catalogue role is disabled by default. Loading definitions does not create model instances, execute code, or imply autonomous inference.
- Role responsibility statements describe scope; actual execution remains dependent on a future verified free-provider adapter and explicit runtime policy.

## Groups

| Group | Roles |
|---|---|
| Executive & Architecture | Chief Orchestrator, Chief Architect, Technical Strategist, System Analyst |
| Research & Engineering | Research Scientist, Principal Engineer, Algorithm Specialist, Data Engineer, Integration Engineer |
| Product & Experience | Product Strategist, UI/UX Designer, Accessibility Specialist, Platform Specialist |
| Performance & Infrastructure | Performance Engineer, Database Engineer, DevOps Engineer, Reliability Engineer |
| Security & Quality | Red Team, Security Engineer, QA Engineer, Independent Auditor |
| Continuous Evolution | Technical Debt Specialist, Evolution Researcher, Release Manager |

## Safety and limitations

The catalogue is descriptive metadata, not 24 concurrently running LLM agents. No provider credentials, paid inference, external network access, GitHub write authority, or secret access is added in this phase. Concurrency remains capped by the existing scheduler configuration. Roles must be deliberately enabled by a later governed runtime configuration.
