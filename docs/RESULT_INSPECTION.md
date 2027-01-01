# Task-agent result inspection

BotAI stores task-agent results only when an application explicitly configures a
`TaskAgentResultStore` and calls its persistence API. The command-line interface
provides read-only inspection; it never invokes an agent or a model provider.

## Inspect stored metadata

The default file is `.botai/results.jsonl`.

```bash
python -m botai --list-agent-results
```

The output contains record ID, task ID, role ID, step ID, generation and storage
timestamps, and whether an idempotency key is present. It deliberately excludes
the generated response text and the idempotency key value.

## Filter results

Use any combination of the following options:

- `--result-id ID`: select one exact stored record.
- `--result-task-id ID`: filter by task.
- `--result-role-id ID`: filter by specialist role.
- `--result-step-id ID`: filter by plan step.
- `--result-limit N`: retain at most the newest N matching records (default: 100).
- `--result-file PATH`: inspect a non-default JSONL file.

Example:

```bash
python -m botai \
  --result-task-id task-123 \
  --result-role-id engineer \
  --result-limit 20
```

Filters are combined with AND semantics. A missing result file produces an empty
list. Invalid JSONL records and invalid UTF-8 are reported as read errors; inspection
does not silently skip corrupted records.

## Privacy and safety

- Inspection is read-only and does not call an inference provider.
- Metadata output never includes generated response text or the idempotency key.
- The result store may contain sensitive generated content. Keep the JSONL file
  private and apply appropriate local filesystem access controls.
- The CLI does not upload result records to GitHub or any external service.
