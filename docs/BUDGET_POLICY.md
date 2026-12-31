# Free-only Budget Policy

BotAI is configured for free-only operation. Paid services, billing activation, larger paid runners, and paid AI fallback are disabled. When a verified free provider quota is exhausted, the run must stop rather than switch to a paid provider. Automatic provider retries are disabled (`max_retries: 0`); failed calls consume the local run allowance and must not be replayed automatically.

GitHub Actions and external providers can change their quotas and terms. The policy does not promise unlimited free execution; verify current account limits before enabling workloads.
