"""Optional MCP front end. Only the numerical operations cross the sandbox boundary."""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from jsonschema import Draft202012Validator
from mcp import types

from .catalog import ABOUT, definitions
from .mcp_server import Session, serve


def catalog() -> list[types.Tool]:
    def tool(name: str, description: str, fields: dict[str, Any]) -> types.Tool:
        return types.Tool(
            name=name,
            description=description,
            inputSchema={
                "type": "object",
                "properties": fields,
                "required": [next(iter(fields))],
                "additionalProperties": False,
            },
            annotations=types.ToolAnnotations(
                readOnlyHint=True,
                destructiveHint=False,
                openWorldHint=False,
                idempotentHint=False,
            ),
        )

    return [
        tool(
            "layout_search",
            "List operations with an empty query. Supply an exact operation name to load its input schema.",
            {"query": {"type": "string", "maxLength": 80}},
        ),
        tool(
            "layout_execute",
            "Run bounded Python in Monty. Input is data. Use call('rig', args) etc. Last expression is returned. Reuse rig_id across calls. No host files or network.",
            {
                "code": {"type": "string", "minLength": 1, "maxLength": 8192},
                "data": {"type": "object"},
            },
        ),
    ]


class CodeMode:
    def __init__(self) -> None:
        self.session = Session()
        self.schemas = {
            t.name.removeprefix("layout_"): t.inputSchema for t in definitions()
        }
        self.validators = {k: Draft202012Validator(v) for k, v in self.schemas.items()}

    def dispatch(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "layout_search":
            query = arguments["query"].strip().lower().removeprefix("layout_")
            if query in self.schemas:
                return {
                    "op": query,
                    "description": ABOUT[query],
                    "input": self.schemas[query],
                }
            return {
                "operations": [
                    k for k, v in ABOUT.items() if query in (k + " " + v).lower()
                ]
            }
        if name != "layout_execute":
            raise ValueError("Unknown tool")
        if len(json.dumps(arguments, allow_nan=False)) > 1_000_000:
            raise ValueError("Reduce input or run locally")
        from pydantic_monty import Monty

        calls = 0
        # Preserve evidence of review and blocked results even if the code filters them.
        issues: list[str] = []

        def call(op: str, args: dict[str, Any]) -> dict[str, Any]:
            nonlocal calls
            calls += 1
            if calls > 12 or op not in self.validators:
                raise ValueError("Unknown operation or call budget exceeded")
            if len(json.dumps(args, allow_nan=False)) > 1_000_000:
                raise ValueError("Reduce operation input")
            problem = next(self.validators[op].iter_errors(args), None)
            if problem:
                raise ValueError(
                    f"Invalid {op} input at {problem.json_path} ({problem.validator})"
                )
            result = self.session.dispatch("layout_" + op, args)
            if result["status"] != "ok":
                issues.append(op + "." + result["status"])
            return result

        with (
            Monty(max_processes=1) as pool,
            pool.checkout(
                limits={
                    "max_memory": 32_000_000,
                    "max_feed_duration_secs": 3,
                    "max_suspensions": 32,
                    "max_recursion_depth": 48,
                    "max_total_sleep_secs": 0,
                }
            ) as sandbox,
        ):
            value = sandbox.feed_run(
                arguments["code"],
                inputs={"data": arguments.get("data", {})},
                external_lookup={"call": call},
                print_callback=lambda *_: None,
            )
        if len(json.dumps(value, allow_nan=False)) > 16_384:
            raise ValueError("Return a smaller result or use the local CLI for export")
        return {"calls": calls, "issues": issues, "result": value}


def main() -> None:
    if sys.version_info < (3, 11):
        raise SystemExit("Code Mode requires Python 3.11+ and the code extra")
    asyncio.run(serve(catalog, CodeMode().dispatch))


if __name__ == "__main__":
    main()
