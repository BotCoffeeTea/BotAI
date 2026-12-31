# Groq Adapter (Opt-in)

## Status

`botai.groq_provider.GroqFreeAdapter` is an optional adapter. It is not
constructed by the CLI, Orchestrator, or CI, and no live request is made by
tests. The application must explicitly construct it and pass it to
`GuardedProvider`.

## Free-plan attestation and limits

Groq's public API does not document a preflight endpoint that proves an
account's plan is Free before an inference request. Therefore
`free_access_confirmed=True` is an explicit operator attestation, not an
automated verification. The account owner must inspect the Groq Console and
confirm the account has not been upgraded to Developer or another paid tier.

The adapter applies a local per-instance request cap, serializes concurrent
calls against that cap, rejects prompts above a configurable character limit
(default 12,000), and observes the `x-ratelimit-remaining-requests` response
header when present. Response bodies are read with a strict byte ceiling
(default 1,000,000 bytes) to avoid unbounded response buffering. This is a
conservative guard, not a durable cross-process or daily quota ledger and not a guarantee of
provider-side free quota. A 429 response opens a circuit for that adapter
instance. No retries, model changes, account changes, or paid fallback occur.

Groq's current limits are organization- and model-specific; consult the
account's Limits page. A Developer-tier upgrade requires a payment method.
BotAI must not perform that upgrade.

## Credentials

- Store `GROQ_API_KEY` only as a GitHub Actions secret or runtime secret.
- Never put API keys in source code, workflow YAML, test fixtures, logs, or
  task memory.
- Do not echo request headers or provider response bodies in exceptions.
- Never use real credentials in CI.

## Example (manual application wiring only)

```python
import os

from botai.groq_provider import GroqFreeAdapter
from botai.provider import GuardedProvider

adapter = GroqFreeAdapter(
    api_key=os.environ["GROQ_API_KEY"],
    model=os.environ["BOTAI_GROQ_MODEL"],
    # Set True only after the account owner verifies the account is Free.
    free_access_confirmed=os.environ.get("BOTAI_GROQ_FREE_CONFIRMED") == "true",
    max_requests=5,
    max_output_tokens=512,
    max_prompt_chars=12_000,
    max_response_bytes=1_000_000,
)
provider = GuardedProvider(adapter, max_calls_per_run=5)
```

The example is not enabled by the repository. The owner must separately
approve live use, supply the secret through the approved secret manager, and
confirm the selected model's current Free availability. Do not enable billing
or a paid plan.

## Data handling

Groq states that inference inputs and outputs are not retained by default,
but may be temporarily logged for reliability or abuse investigations unless
Zero Data Retention (ZDR) is enabled. Enable ZDR in the Groq Console before
sending private source code if the setting is available to the account.
Review Groq's current terms and data controls before use.

Official references:

- [Groq API Reference](https://console.groq.com/docs/api-reference)
- [Groq Rate Limits](https://console.groq.com/docs/rate-limits)
- [Groq API Errors](https://console.groq.com/docs/errors)
- [Groq Data Retention](https://console.groq.com/docs/your-data)
- [Groq Billing FAQs](https://console.groq.com/docs/billing-faqs)
