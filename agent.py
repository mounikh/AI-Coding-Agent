from __future__ import annotations
import json
import re
from typing import Dict, Any, List
from rich.console import Console
from rich.panel import Panel

from config import settings
from memory import WorkingMemory
from tools import IMPLEMENTATIONS
from interface import banner, ask_user, show_tool_result

# Gemini SDK
import google.generativeai as genai
from google.api_core import exceptions as google_exceptions

console = Console()

def _available_tools_prompt() -> str:
    """
    Build a concise tool description string from IMPLEMENTATIONS.
    Keeps the system prompt accurate even if you add tools later.
    """
    tool_lines = []
    for name in IMPLEMENTATIONS.keys():
        if name == "read_file":
            tool_lines.append("read_file(path)")
        elif name == "search_codebase":
            tool_lines.append("search_codebase(term, root?)")
        elif name == "git_status":
            tool_lines.append("git_status()")
        elif name == "run_tests":
            tool_lines.append("run_tests(cmd?)")
        else:
            # Generic form for any future tools
            tool_lines.append(f"{name}(...)")
    return ", ".join(tool_lines)

SYSTEM_PROMPT_BASE = (
    "You are a cautious coding agent. Given a user request and available tools, "
    "choose exactly one tool to call with JSON only. If none fits, return a 'respond' "
    "action with a brief answer.\n"
    "Return strictly JSON (no code fences, no extra text): "
    "{action: <tool|respond>, args: {...}, rationale: <short>}."
)

def _strip_code_fences(text: str) -> str:
    """
    Strip ```json ... ``` or ``` ... ``` fences if model wraps JSON.
    """
    t = text.strip()
    if t.startswith("```"):
        # Remove opening/closing triple backticks and optional 'json' language tag
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()

def _extract_json(text: str) -> str | None:
    """
    Try to pull out the first top-level {...} JSON object from the text,
    in case the model added extra chatter.
    """
    # Fast path: already looks like a JSON object
    t = text.strip()
    if t.startswith("{") and t.endswith("}"):
        return t

    # Fallback: find the first balanced {...}
    stack = []
    start = None
    for i, ch in enumerate(t):
        if ch == '{':
            stack.append(i)
            if start is None:
                start = i
        elif ch == '}':
            if stack:
                stack.pop()
                if not stack and start is not None:
                    candidate = t[start:i+1]
                    return candidate
    return None

def _safe_parse_plan(raw_text: str) -> Dict[str, Any]:
    """
    Normalize model output and parse into the {action, args, rationale} shape.
    """
    content = _strip_code_fences(raw_text)
    json_str = _extract_json(content) or content

    try:
        plan = json.loads(json_str)
        # Minimal validation & defaults
        if not isinstance(plan, dict):
            raise ValueError("Plan is not a JSON object")
        action = plan.get("action") or "respond"
        args = plan.get("args") or {}
        rationale = plan.get("rationale") or ""
        if not isinstance(args, dict):
            args = {}
        return {"action": action, "args": args, "rationale": rationale}
    except Exception:
        # Fall back to a direct respond if parsing fails
        return {"action": "respond", "args": {"text": raw_text}, "rationale": "fallback"}

def _gemini_generate(prompt: str, primary_model: str) -> str:
    """
    Generate with the configured model; on quota exhaustion, fallback to 1.5-flash.
    On any other error, raise to caller for graceful degrade.
    """
    genai.configure(api_key=settings.gemini_api_key)

    # Try primary model
    try:
        model = genai.GenerativeModel(primary_model)
        resp = model.generate_content(prompt)
        return resp.text or ""
    except google_exceptions.ResourceExhausted:
        # Fallback to flash on quota issues
        console.print(Panel(
            f"⚠️ Quota exceeded for model [bold]{primary_model}[/bold]. "
            "Retrying with [bold]gemini-1.5-flash[/bold] ...",
            border_style="yellow"
        ))
        model = genai.GenerativeModel("gemini-1.5-flash")
        resp = model.generate_content(prompt)
        return resp.text or ""

SYSTEM_PROMPT = f"""{SYSTEM_PROMPT_BASE}
Tools available: {_available_tools_prompt()}."""

def llm_plan(user_msg: str, memory_messages: List[Dict[str, str]]) -> Dict[str, Any]:
    if not settings.is_valid:
        raise RuntimeError("Set GEMINI_API_KEY first.")

    # Trim context to avoid quota/token exhaustion
    history_text = ""
    for m in memory_messages[-settings.max_context_messages:]:
        role = (m.get("role") or "").upper()
        content = m.get("content") or ""
        history_text += f"{role}: {content}\n"

    prompt = f"{SYSTEM_PROMPT}\n\n{history_text}\nUSER: {user_msg}"

    try:
        raw = _gemini_generate(prompt, settings.model)
    except Exception as e:
        # Absolute fallback: if LLM call fails for any reason, return a respond
        return {
            "action": "respond",
            "args": {"text": f"(LLM error) {type(e).__name__}: {e}"},
            "rationale": "error-fallback",
        }

    return _safe_parse_plan(raw)

def dispatch(action: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if action in IMPLEMENTATIONS:
        fn = IMPLEMENTATIONS[action]
        try:
            if action == "read_file":
                return fn(args.get("path", ""))
            if action == "search_codebase":
                return fn(args.get("term", ""), args.get("root"))
            if action == "git_status":
                return fn()
            if action == "run_tests":
                return fn(args.get("cmd"))
            # If you add more tools later, they will be routed here automatically.
            return fn(**args)
        except Exception as e:
            return {"ok": False, "error": str(e)}
    elif action == "respond":
        return {"ok": True, "message": args.get("text", "(no message)")}
    else:
        return {"ok": False, "error": f"Unknown action: {action}"}

def main() -> None:
    if not settings.is_valid:
        console.print(Panel("Set GEMINI_API_KEY before running.", border_style="red"))
        raise SystemExit(1)

    mem = WorkingMemory(capacity=settings.max_context_messages)
    banner()

    while True:
        user_msg = ask_user()
        if user_msg.strip().lower() in {"exit", "quit"}:
            console.print("Goodbye!")
            break

        plan = llm_plan(user_msg, mem.as_chat())
        action = plan.get("action", "respond")
        args = plan.get("args", {})
        rationale = plan.get("rationale", "")

        console.print(Panel.fit(
            f"[bold]Plan:[/] action={action} args={args} | {rationale}",
            border_style="cyan"
        ))

        res = dispatch(action, args)

        if action == "respond":
            console.print(res.get("message", ""))
        else:
            show_tool_result(action, res)

        # Add to working memory (truncate long strings)
        mem.add("user", user_msg[:2000])
        mem.add("assistant", json.dumps(
            {"action": action, "result_ok": res.get("ok", False)}
        )[:2000])

if __name__ == "__main__":
    main()
