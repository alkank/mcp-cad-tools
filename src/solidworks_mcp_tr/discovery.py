"""Discovery mode: three gateway tools in place of the full tool list.

With 120+ tools the full list fills much of a model's context before any work starts. In discovery mode
(`--tool-mode discovery`) the client sees only find_tools, describe_tool and call_tool; every other tool stays in
a catalog and runs through call_tool with the same checks (read-only mode, document protection, audit, timeouts)
as when it is called directly.
"""

from __future__ import annotations

import re
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp_types import CallToolResult, ToolAnnotations
from pydantic import Field

from . import compat
from .errors import SwError

GATEWAY = ("find_tools", "describe_tool", "call_tool")

INSTRUCTIONS = """\
Discovery mode: only find_tools, describe_tool and call_tool are listed. The tools named in these instructions
exist and run through call_tool(name, arguments). find_tools(query) searches them by name and description;
describe_tool(name) gives a tool's full description and input schema. Read the schema before the first call of a
tool, then call it with call_tool. Each result is the tool's own result. A tool's levels say per SOLIDWORKS
version whether a live test has run it (verified) or not (pilot: check its result with extra care).
"""

_WORD = re.compile(r"[a-z0-9]+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower().replace("_", " "))


def _summary(description: str) -> str:
    first = " ".join((description or "").split())
    end = first.find(". ")
    return first if end < 0 else first[: end + 1]


def _score(query: list[str], name: str, description: str) -> float:
    name_words, desc_words = set(_words(name)), _words(description)
    desc_set = set(desc_words)
    score = 0.0
    for q in query:
        if q in name_words:
            score += 5
        elif any(w.startswith(q) for w in name_words):
            score += 3
        if q in desc_set:
            score += 1 + 2 / (1 + desc_words.index(q) / 20)  # words early in the description weigh more
        elif len(q) >= 4 and any(w.startswith(q) for w in desc_set):
            score += 0.5
    phrase = " ".join(query)
    if phrase in name.replace("_", " "):
        score += 4
    if len(query) > 1 and phrase in " ".join(desc_words):
        score += 4
    return score


def install(mcp: MCPServer, catalog: MCPServer) -> None:
    """Replace the tools listed by `mcp` with the three gateway tools that reach `catalog`."""
    for t in list(mcp._tool_manager.list_tools()):
        mcp.remove_tool(t.name)

    def catalog_tools() -> dict[str, Any]:
        return {t.name: t for t in catalog._tool_manager.list_tools()}

    def find_tools(
        query: Annotated[str, Field(description="What you want to do, in a few words, e.g. 'hole table', 'export step', 'fillet edges'.")] = "",
        limit: Annotated[int, Field(ge=1, le=50, description="Most tools to return.")] = 12,
    ) -> dict:
        """Search the SOLIDWORKS tools by name and description. An empty query lists every tool name."""
        tools = catalog_tools()
        if not query.strip():
            return {"count": len(tools), "tools": sorted(tools)}
        words = _words(query)
        ranked = sorted(((_score(words, n, t.description or ""), n) for n, t in tools.items()), key=lambda x: (-x[0], x[1]))
        hits = [(s, n) for s, n in ranked if s > 0][:limit]
        if not hits:
            raise SwError(f"No tool matches '{query}'. Try other words, or find_tools() for the full list.")
        out = []
        for _, n in hits:
            t = tools[n]
            ann = t.annotations
            out.append({"name": n, "summary": _summary(t.description or ""),
                        "changes_model": not (ann and ann.read_only_hint),
                        "verified_on": [y for y, lvl in compat.levels(n).items() if lvl == "verified"]})
        return {"tools": out}

    def describe_tool(name: Annotated[str, Field(description="Tool name from find_tools.")]) -> dict:
        """Full description, input schema and side effects of one tool, to read before its first call_tool."""
        tools = catalog_tools()
        t = tools.get(name)
        if t is None:
            raise SwError(f"No tool named '{name}'. Use find_tools to search.")
        ann = t.annotations
        return {"name": name, "description": t.description, "input_schema": t.parameters,
                "changes_model": not (ann and ann.read_only_hint), "destructive": bool(ann and ann.destructive_hint),
                "levels": compat.levels(name)}

    async def call_tool(
        name: Annotated[str, Field(description="Tool name from find_tools.")],
        arguments: Annotated[dict[str, Any] | None, Field(description="The tool's arguments, as its input schema in describe_tool gives them.")] = None,
    ) -> CallToolResult:
        """Run one SOLIDWORKS tool by name. The result is that tool's own result."""
        if name in GATEWAY:
            raise SwError(f"{name} is a discovery tool: call it directly.")
        if name not in catalog_tools():
            raise SwError(f"No tool named '{name}'. Use find_tools to search.")
        return await catalog.call_tool(name, arguments or {})

    ro = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    mcp.add_tool(find_tools, annotations=ro, structured_output=False)
    mcp.add_tool(describe_tool, annotations=ro, structured_output=False)
    # call_tool may run any tool, destructive ones included
    mcp.add_tool(call_tool, annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False),
                 structured_output=False)
