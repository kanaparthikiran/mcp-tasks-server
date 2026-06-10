"""mcp-tasks-server: a small MCP server backed by SQLite.

Run directly:  python server.py

Speaks MCP over stdio per the spec. Tools are declared with explicit JSON
schemas so the LLM client gets unambiguous parameter contracts.
"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool


def _db_path() -> Path:
    """Resolve the database path, confined to the user's home directory."""
    override = os.environ.get("MCP_TASKS_DB")
    if override:
        path = Path(override).expanduser().resolve()
    else:
        path = Path.home() / ".local" / "share" / "mcp-tasks" / "tasks.db"

    home = Path.home().resolve()
    if home not in path.parents and path != home:
        raise ValueError(f"db path must be under {home}: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _conn():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _init_schema() -> None:
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )


# Tool implementations

def _add_task(args: dict) -> dict:
    title = args["title"]
    notes = args.get("notes", "")
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO tasks(title, notes) VALUES (?, ?)",
            (title, notes),
        )
        return {"id": cur.lastrowid, "title": title, "status": "open"}


def _list_tasks(args: dict) -> dict:
    status = args.get("status")
    with _conn() as c:
        if status:
            rows = c.execute(
                "SELECT id, title, notes, status, created_at FROM tasks WHERE status = ? ORDER BY id",
                (status,),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT id, title, notes, status, created_at FROM tasks ORDER BY id"
            ).fetchall()
        return {"tasks": [dict(r) for r in rows]}


def _complete_task(args: dict) -> dict:
    task_id = int(args["id"])
    with _conn() as c:
        cur = c.execute(
            "UPDATE tasks SET status = 'done' WHERE id = ?", (task_id,)
        )
        if cur.rowcount == 0:
            return {"error": f"task {task_id} not found"}
        return {"id": task_id, "status": "done"}


def _delete_task(args: dict) -> dict:
    task_id = int(args["id"])
    with _conn() as c:
        cur = c.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cur.rowcount == 0:
            return {"error": f"task {task_id} not found"}
        return {"id": task_id, "deleted": True}


def _summarize_by_status(_args: dict) -> dict:
    with _conn() as c:
        rows = c.execute(
            "SELECT status, COUNT(*) AS n FROM tasks GROUP BY status"
        ).fetchall()
        return {"counts": {r["status"]: r["n"] for r in rows}}


# Tool registration

TOOLS: dict[str, tuple[Tool, callable]] = {
    "add_task": (
        Tool(
            name="add_task",
            description="Insert a new task. Returns the new task's id.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1},
                    "notes": {"type": "string"},
                },
                "required": ["title"],
            },
        ),
        _add_task,
    ),
    "list_tasks": (
        Tool(
            name="list_tasks",
            description="List tasks, optionally filtered by status (open|done).",
            inputSchema={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["open", "done"]},
                },
            },
        ),
        _list_tasks,
    ),
    "complete_task": (
        Tool(
            name="complete_task",
            description="Mark a task complete by id.",
            inputSchema={
                "type": "object",
                "properties": {"id": {"type": "integer"}},
                "required": ["id"],
            },
        ),
        _complete_task,
    ),
    "delete_task": (
        Tool(
            name="delete_task",
            description="Hard-delete a task by id.",
            inputSchema={
                "type": "object",
                "properties": {"id": {"type": "integer"}},
                "required": ["id"],
            },
        ),
        _delete_task,
    ),
    "summarize_by_status": (
        Tool(
            name="summarize_by_status",
            description="Return counts of tasks grouped by status.",
            inputSchema={"type": "object", "properties": {}},
        ),
        _summarize_by_status,
    ),
}


# Server wiring

server = Server("tasks")


@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return [tool for tool, _ in TOOLS.values()]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    arguments = arguments or {}
    entry = TOOLS.get(name)
    if entry is None:
        return [TextContent(type="text", text=json.dumps({"error": f"unknown tool: {name}"}))]
    _, fn = entry
    try:
        result = fn(arguments)
    except Exception as exc:  # surface errors to the client; do not crash
        result = {"error": f"{type(exc).__name__}: {exc}"}
    return [TextContent(type="text", text=json.dumps(result))]


async def main() -> None:
    _init_schema()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
