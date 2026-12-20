# Installing RAGbase Shield MCP Server (for AI coding assistants like Cline)

RAGbase Shield is a local, reversible PII pseudonymisation MCP server (stdio, Apache-2.0, zero network calls, zero telemetry).

## Prerequisites

- `uv` (`https://astral.sh/uv`) installed (`uvx` available on `PATH`). No API keys or environment variables are required.

## MCP Server Configuration

Add the following entry to your MCP settings (`cline_mcp_settings.json` or equivalent):

```json
{
  "mcpServers": {
    "ragbase-shield": {
      "command": "uvx",
      "args": [
        "--from",
        "https://github.com/ragbase/ragbase-shield/releases/download/v0.4.6/ragbase_shield-0.4.6-py3-none-any.whl",
        "ragbase-shield",
        "mcp"
      ]
    }
  }
}
```

## Verification

1. Start or reload MCP servers in the client.
2. Confirm the 6 local Shield tools are available (list dossiers, list documents, read masked document, search, save final draft with local name restoration, status).
3. Optional CLI health check:

```sh
uvx --from https://github.com/ragbase/ragbase-shield/releases/download/v0.4.6/ragbase_shield-0.4.6-py3-none-any.whl ragbase-shield doctor
```

On headless environments without an OS keychain, set `RAGBASE_SHIELD_KEYRING=0` in the server `env` block.
