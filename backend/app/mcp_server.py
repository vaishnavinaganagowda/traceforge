"""TraceForge stdio MCP Server (JSON-RPC 2.0, zero external SDK dependencies).

Exposes TraceForge's indexed corpus, hybrid retriever, and citation-verified
agent pipeline to any MCP-compatible AI host (Claude Desktop, Cursor, Antigravity).

Run with:
    python3 -m app.mcp_server
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

from app.runtime import state


PROTOCOL_VERSION = "2024-11-05"

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "list_documents",
        "description": "List all engineering documents currently indexed inside TraceForge.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "search_docs",
        "description": "Retrieve ranked chunks using BM25, dense vectors, or hybrid RRF fusion.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Technical search query"},
                "mode": {
                    "type": "string",
                    "enum": ["bm25", "dense", "hybrid"],
                    "default": "hybrid",
                },
                "top_k": {"type": "integer", "minimum": 1, "maximum": 10, "default": 4},
            },
            "required": ["query"],
        },
    },
    {
        "name": "ask_verified",
        "description": (
            "Run the self-corrective Agentic RAG pipeline with citation verification "
            "and automatic refusal guardrails."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Question to answer from corpus"},
                "mode": {
                    "type": "string",
                    "enum": ["bm25", "dense", "hybrid"],
                    "default": "hybrid",
                },
                "top_k": {"type": "integer", "minimum": 1, "maximum": 8, "default": 4},
            },
            "required": ["query"],
        },
    },
    {
        "name": "compare_retrieval",
        "description": "Compare BM25 vs Dense vs Hybrid RRF rankings side-by-side.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 8, "default": 5},
            },
            "required": ["query"],
        },
    },
]


def _handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "list_documents":
        payload = state.db.list_documents()
    elif name == "search_docs":
        payload = state.retriever.retrieve(
            query=str(args["query"]),
            mode=str(args.get("mode", "hybrid")),
            top_k=int(args.get("top_k", 4)),
        )
    elif name == "ask_verified":
        res = state.pipeline.run(
            query=str(args["query"]),
            mode=str(args.get("mode", "hybrid")),
            top_k=int(args.get("top_k", 4)),
        )
        state.db.save_trace(res)
        payload = {
            "trace_id": res["trace_id"],
            "answer": res["answer"],
            "citations": res["citations"],
            "verification": res["verification"],
            "latency_ms": res["latency_ms"],
        }
    elif name == "compare_retrieval":
        payload = state.retriever.compare(
            query=str(args["query"]),
            top_k=int(args.get("top_k", 5)),
        )
    else:
        raise ValueError(f"Unknown tool: {name}")

    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "isError": False,
    }


def _rpc_result(req_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_message(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return _rpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "traceforge-mcp", "version": "1.0.0"},
            },
        )
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return _rpc_result(req_id, {})
    if method == "tools/list":
        return _rpc_result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        try:
            result = _handle_tool_call(str(params.get("name", "")), params.get("arguments") or {})
            return _rpc_result(req_id, result)
        except Exception as exc:
            return _rpc_result(
                req_id,
                {"content": [{"type": "text", "text": str(exc)}], "isError": True},
            )
    if req_id is None:
        return None
    return _rpc_error(req_id, -32601, f"Method not found: {method}")


def main() -> None:
    state.seed_if_empty()
    sys.stderr.write("[traceforge-mcp] ready on stdio\n")
    sys.stderr.flush()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps(_rpc_error(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        response = handle_message(msg)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
