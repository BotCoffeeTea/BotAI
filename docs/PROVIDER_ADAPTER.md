# Provider Adapter Contract

## Purpose

`botai.provider` defines a provider-neutral inference boundary. It does not
select, configure, or contact a commercial or free AI service. A concrete
integration must implement `ProviderAdapter` and supply truthful, current
access information from the provider.

## Mandatory checks

Before every inference request, `GuardedProvider` requires:

- Explicit verification that the account/model access is free.
- Positive remaining free quota.
- Paid fallback disabled.
- Remaining BotAI per-run call budget.

If any check fails, BotAI refuses to dispatch the request. Calls are counted
before dispatch; failures do not automatically retry. The adapter must not
silently switch models, plans, accounts, or billing modes.

## Security requirements for concrete adapters

- Keep credentials outside source code and repository files.
- Never include credentials in prompts, exceptions, logs, or memory events.
- Do not claim free access based only on a model name or an undocumented
  assumption. Verify current provider terms, account plan, and quota.
- Do not activate billing or request additional permissions.
- Do not implement paid fallback.
- Treat provider responses as untrusted data.
- Add provider-specific tests using mocks before enabling live requests.

## Current limitation

No live provider adapter is included. The repository currently contains only
the interface, guard, and deterministic tests. Live inference remains disabled
until a provider is separately evaluated and its free-access/quota reporting
can be verified without billing activation.


## Optional Groq adapter

An opt-in, dependency-free Groq chat-completions adapter is available in
`botai.groq_provider`. It is not enabled by default and is covered by mocked
HTTP tests only. See [Groq Adapter](GROQ_ADAPTER.md) for the manual free-plan
attestation, local request cap, rate-limit circuit breaker, credential handling,
and activation requirements. No API key or live provider call is included.
