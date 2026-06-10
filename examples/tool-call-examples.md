# Example MCP tool calls — `mcp-tasks-server`

These are the JSON-RPC payloads an MCP client (Claude Desktop, custom agent,
etc.) sends and receives over stdio. The actual transport framing is handled
by the `mcp` library; this file shows just the tool-call request/response
shapes.

## list_tools (handshake)

Request:

```json
{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
```

Response (truncated to one tool for brevity):

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "add_task",
        "description": "Insert a new task. Returns the new task's id.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "title": {"type": "string", "minLength": 1},
            "notes": {"type": "string"}
          },
          "required": ["title"]
        }
      }
    ]
  }
}
```

## add_task

Request:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "add_task",
    "arguments": {
      "title": "Review NVIDIA agent platform RFC",
      "notes": "Focus on the planner/reviewer split; comment on memory contract"
    }
  }
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {"type": "text", "text": "{\"id\": 1, \"title\": \"Review NVIDIA agent platform RFC\", \"status\": \"open\"}"}
    ]
  }
}
```

## list_tasks (filtered)

Request:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {"name": "list_tasks", "arguments": {"status": "open"}}
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {"type": "text", "text": "{\"tasks\": [{\"id\": 1, \"title\": \"Review NVIDIA agent platform RFC\", \"notes\": \"...\", \"status\": \"open\", \"created_at\": \"2026-06-01 ...\"}]}"}
    ]
  }
}
```

## complete_task

Request:

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {"name": "complete_task", "arguments": {"id": 1}}
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [{"type": "text", "text": "{\"id\": 1, \"status\": \"done\"}"}]
  }
}
```

## summarize_by_status

Request:

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {"name": "summarize_by_status", "arguments": {}}
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "result": {
    "content": [{"type": "text", "text": "{\"counts\": {\"done\": 1}}"}]
  }
}
```
