# BotAI Guardrails

## Budget policy

Read `policies/budget-policy.json` before every provider-related change. The currently documented policy is:
- `max_calls_per_run: 20`
- `max_retries: 0`
- `paid_fallback: false`
- Stop when free quota is exhausted.

The JSON policy file is authoritative. If its values differ from this reference, follow the current file and update this reference in the same change.

Never:
- Enable paid fallback.
- Add automatic billing or paid-provider switching.
- Retry indefinitely.
- Hide quota exhaustion from the caller.
- Claim that local call caps guarantee provider-side free quota.

## Permissions

Read `policies/permissions-policy.json` before changing access or automation. Require explicit operator approval for:
- Secrets or credentials changes.
- Billing/account plan changes.
- Repository permissions, branch protection or GitHub App access.
- Production resource mutation.
- Publishing, deployment, release or destructive operations.
- Merging a PR into Main.

A user's authorization to edit/push a feature branch is not authorization to merge or deploy.

## Secrets and data

- Never commit API keys, tokens, cookies, private keys or credentials.
- Never print secrets in logs, test snapshots or reports.
- Use environment variables or approved secret storage.
- Treat task prompts, results, workspace files and persistent memory as potentially sensitive.
- PersistentMemory is not encrypted by default. Do not store secrets or sensitive personal data in it.
- WorkspaceManager is not an execution sandbox. Do not run untrusted code merely because it is in a workspace.

## Provider behavior

Groq integration is optional and opt-in. A provider factory's `free_access_confirmed=True` argument represents operator confirmation; it is not an independent verification of account tier or remaining quota. Do not enable a provider or make a live network call during tests unless explicitly required and safely bounded.

## Safety defaults

- Fail closed on missing or invalid policy.
- Bound concurrency and resource use.
- Use finite timeouts for external I/O.
- Keep retries disabled unless a reviewed policy change explicitly allows bounded retries.
- Preserve auditability.
- Do not silently weaken validation or quality gates to make CI green.
- Never mark a task successful when a required operation failed or was skipped.
