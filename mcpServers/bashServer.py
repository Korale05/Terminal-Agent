import os
import subprocess
import tempfile
from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("bash-server")

MAX_LINES = 80
MAX_CHARS = 3500  # Keep tail output compact for an 8K context window
DEFAULT_TIMEOUT = 30
MAX_TIMEOUT = 120


def _truncate_tail(text: str) -> tuple[str, str | None]:
    """Keep the last MAX_LINES / MAX_CHARS (where errors appear) and save full output to a temp file."""
    lines = text.splitlines()
    if len(lines) <= MAX_LINES and len(text) <= MAX_CHARS:
        return text, None

    tmp = tempfile.NamedTemporaryFile(
        delete=False, prefix="agent-bash-", suffix=".txt", mode="w", encoding="utf-8"
    )
    tmp.write(text)
    tmp.close()

    tail_lines = lines[-MAX_LINES:]
    tail = "\n".join(tail_lines)
    if len(tail) > MAX_CHARS:
        tail = tail[-MAX_CHARS:]

    shown = len(tail.splitlines())
    notice = (
        f"... [truncated: showing last {shown} of {len(lines)} lines. "
        f"Full output saved to {tmp.name}]"
    )
    return f"{notice}\n{tail}", tmp.name


@mcp.tool()
def run_bash(command: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Execute a shell command in the current working directory.
    Returns combined stdout and stderr (tail-truncated if large) plus exit code on failure.
    """
    if not command.strip():
        return "Error: Command cannot be empty."

    safe_timeout = max(1, min(timeout, MAX_TIMEOUT))

    try:
        res = subprocess.run(
            command,
            shell=True,
            cwd=os.getcwd(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=safe_timeout,
        )
    except subprocess.TimeoutExpired as e:
        partial = ((e.stdout or "") + (e.stderr or "")).strip()
        if partial:
            truncated, _ = _truncate_tail(partial)
            return f"{truncated}\n\nError: Command timed out after {safe_timeout} seconds."
        return f"Error: Command timed out after {safe_timeout} seconds."
    except Exception as e:
        return f"Error executing command: {e}"

    combined = (res.stdout + res.stderr).strip()
    if not combined:
        output = "(no output)"
    else:
        output, _ = _truncate_tail(combined)

    if res.returncode != 0:
        return f"{output}\n\nCommand exited with code {res.returncode}"
    return output


if __name__ == "__main__":
    mcp.run()