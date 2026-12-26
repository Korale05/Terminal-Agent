import difflib
from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("write-server")

MAX_DIFF_CHARS = 2000  # Keep diff previews compact for an 8K context window


def _resolve_safe_path(path: str) -> Path:
    """Resolve a path and prevent writing outside the current working directory."""
    cwd = Path.cwd().resolve()
    target = (cwd / path).resolve()
    if cwd != target and cwd not in target.parents:
        raise ValueError(f"Access denied: '{path}' is outside the working directory ({cwd}).")
    return target


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Create a new file or overwrite an existing file. Automatically creates parent directories."""
    try:
        p = _resolve_safe_path(path)
        if p.exists() and p.is_dir():
            return f"Error: '{path}' is a directory, not a file."

        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

        line_count = len(content.splitlines())
        return f"Successfully wrote {line_count} lines to '{path}'."
    except Exception as e:
        return f"Error writing '{path}': {e}"


@mcp.tool()
def edit_file(path: str, old_text: str, new_text: str) -> str:
    """Replace an exact snippet of text in an existing file. Fails if old_text is missing or ambiguous."""
    try:
        p = _resolve_safe_path(path)
        if not p.exists():
            return f"Error: File not found: '{path}'."
        if p.is_dir():
            return f"Error: '{path}' is a directory."
        if not old_text:
            return "Error: 'old_text' cannot be empty."

        original = p.read_text(encoding="utf-8")
        count = original.count(old_text)

        if count == 0:
            return f"Error: 'old_text' not found in '{path}'. Re-read the file to check exact spacing/indentation."
        if count > 1:
            return f"Error: 'old_text' matched {count} times in '{path}'. Include more surrounding lines so it is unique."

        updated = original.replace(old_text, new_text, 1)
        p.write_text(updated, encoding="utf-8")

        diff = "\n".join(
            difflib.unified_diff(
                original.splitlines(),
                updated.splitlines(),
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                lineterm="",
                n=2,
            )
        )
        if len(diff) > MAX_DIFF_CHARS:
            diff = diff[:MAX_DIFF_CHARS] + "\n... [diff truncated]"

        return f"Successfully edited '{path}'.\n\n{diff}"
    except Exception as e:
        return f"Error editing '{path}': {e}"


if __name__ == "__main__":
    mcp.run()