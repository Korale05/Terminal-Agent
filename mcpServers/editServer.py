import difflib
from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("edit-server")

MAX_DIFF_CHARS = 2000  # Keep diff previews compact for an 8K context window


def _resolve_safe_path(path: str) -> Path:
    """Resolve a path and prevent editing outside the current working directory."""
    cwd = Path.cwd().resolve()
    target = (cwd / path).resolve()
    if cwd != target and cwd not in target.parents:
        raise ValueError(f"Access denied: '{path}' is outside the working directory ({cwd}).")
    return target


@mcp.tool()
def edit_file(path: str, old_text: str, new_text: str, replace_all: bool = False) -> str:
    """Replace an exact snippet of text in an existing file.
    Fails if old_text is not found, or if it matches multiple times (unless replace_all=True).
    """
    try:
        p = _resolve_safe_path(path)
        if not p.exists():
            return f"Error: File not found: '{path}'."
        if p.is_dir():
            return f"Error: '{path}' is a directory."
        if not old_text:
            return "Error: 'old_text' cannot be empty."
        if old_text == new_text:
            return "Error: 'old_text' and 'new_text' are identical. No changes made."

        # Read raw bytes to detect and preserve CRLF vs LF line endings
        raw = p.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        original = raw.decode("utf-8").replace("\r\n", "\n")

        norm_old = old_text.replace("\r\n", "\n")
        norm_new = new_text.replace("\r\n", "\n")

        count = original.count(norm_old)
        if count == 0:
            return (
                f"Error: 'old_text' not found in '{path}'. "
                "Re-read the file to check exact indentation, quotes, or whitespace."
            )
        if count > 1 and not replace_all:
            return (
                f"Error: 'old_text' matched {count} times in '{path}'. "
                "Include 2-3 more surrounding lines to make it unique, or set replace_all=True."
            )

        updated = (
            original.replace(norm_old, norm_new)
            if replace_all
            else original.replace(norm_old, norm_new, 1)
        )

        # Write back using the file's original line endings
        p.write_bytes(updated.replace("\n", newline).encode("utf-8"))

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

        replaced = count if replace_all else 1
        return f"Successfully edited '{path}' ({replaced} replacement(s)).\n\n{diff}"
    except Exception as e:
        return f"Error editing '{path}': {e}"


if __name__ == "__main__":
    mcp.run()