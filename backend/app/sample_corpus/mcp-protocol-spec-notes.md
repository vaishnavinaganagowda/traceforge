# Model Context Protocol (MCP) Implementation Notes

## Protocol Architecture
The Model Context Protocol (MCP) standardizes how AI hosts and IDEs connect to external data sources and tools over a structured JSON-RPC 2.0 interface. An MCP architecture separates three roles:
- **Host**: The user-facing AI application coordinating models and permissions.
- **Client**: Maintains a dedicated 1:1 protocol session with a single MCP server.
- **Server**: Exposes capabilities grouped into **Tools** (executable actions), **Resources** (read-only context blobs), and **Prompts** (reusable templates).

## Transport Options
MCP supports two primary transports:
- **stdio**: The host spawns the server as a local subprocess and exchanges newline-delimited JSON-RPC messages over `stdin` and `stdout` (logs must always go to `stderr` so protocol framing is never corrupted).
- **Streamable HTTP**: Used for remote, multi-tenant servers with standard HTTP POST/GET endpoints, optional SSE streaming, and OAuth 2.1 bearer authentication.

## Lifecycle Handshake and Security
Every MCP session begins with an `initialize` request negotiating protocol version and server capabilities, followed by a `notifications/initialized` message. Clients then discover callable tools via `tools/list` and invoke them via `tools/call`.

Production MCP servers should enforce strict JSON Schema input validation, read-only defaults for retrieval tools, explicit confirmation gates for destructive actions, and full audit tracing of every tool invocation with caller identity and execution latency.
