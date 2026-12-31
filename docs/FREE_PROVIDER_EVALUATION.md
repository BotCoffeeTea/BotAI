# Free Provider Evaluation

**Review date:** 2027-01-01  
**Decision:** GroqCloud Free is the preferred candidate for a later, explicitly enabled BotAI integration. It is not configured or enabled by this document.

## Decision criteria

BotAI must remain free-only. A provider is eligible only when:

- The account is on a verified free plan and the selected model is available on that plan.
- The current account/model quota is known before dispatch, or the adapter fails closed.
- No billing activation, paid upgrade, automatic plan change, or paid fallback is possible through BotAI.
- Credentials remain outside Git and logs.
- Data handling is acceptable for the source code being submitted.

## Candidate review

### GroqCloud Free — preferred candidate, pending account verification

Official documentation states that inference inputs and outputs are not retained by default. Groq may temporarily log inputs and outputs for reliability or abuse investigations for up to 30 days; the documentation says customers can enable Zero Data Retention (ZDR) in Data Controls. The service agreement also states that customer inputs and outputs are not used to train Groq models unless the customer explicitly grants permission.

Useful official documentation:

- [Your Data in GroqCloud](https://console.groq.com/docs/your-data)
- [Groq Services Agreement](https://console.groq.com/docs/legal/services-agreement)
- [Rate Limits](https://console.groq.com/docs/rate-limits)
- [Billing FAQs](https://console.groq.com/docs/billing-faqs)

Important limitations:

- Exact limits are organization- and model-specific. The current limits page directs users to the account's Limits page for exact values.
- Rate-limit response headers report remaining request/token quota after an API response. They do not provide a documented preflight endpoint that proves the current plan and remaining quota before the first inference request.
- A 429 response means a limit was reached. BotAI must stop; it must not automatically retry or switch to a paid tier.
- Upgrading to Groq Developer requires a payment method. BotAI must never perform that upgrade.

Therefore, Groq is only a candidate. A future adapter must require an explicit owner confirmation that the account is on Free, a conservative local request cap, strict response-header accounting, no retries, and a circuit breaker on missing or contradictory quota data. It must never claim provider-side quota was pre-verified when only a local cap is known.

### Gemini API Free Tier — not recommended for private repository code

Google's current pricing page states that Free Tier content is used to improve Google products. Its Additional Terms explain that prompts and responses submitted through unpaid services may be reviewed by humans and explicitly warn users not to submit sensitive, confidential, or personal information.

Official documentation:

- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms)
- [Gemini API billing](https://ai.google.dev/gemini-api/docs/billing)

Paid-tier use requires an active Cloud Billing account. That conflicts with BotAI's no-billing/no-paid-service requirement. Gemini Free is therefore excluded for repository source-code analysis.

## Current BotAI state

- No provider is selected as an active runtime dependency.
- No API key or credential has been added to the repository.
- No network request is made by CI or by the provider contract tests.
- No billing account, paid service, or paid fallback is configured.
- `GuardedProvider` remains fail-closed when provider access or quota is not verified.

## Activation gate

A live Groq adapter may be implemented only after the account owner confirms all of the following outside the repository:

1. The Groq account is on the Free plan, not Developer or Enterprise.
2. The exact model and current quota are visible in the account's Limits page.
3. ZDR is enabled in Groq Data Controls if the account offers the setting.
4. The API key is stored as a GitHub Actions secret named `GROQ_API_KEY`; it is never committed or pasted into source files, issues, or logs.
5. The owner explicitly approves adding the adapter and running a small live smoke test.

Until then, live inference stays disabled. This review does not create an account, accept terms, configure secrets, or make provider requests.
