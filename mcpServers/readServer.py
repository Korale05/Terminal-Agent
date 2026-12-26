from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("read-server")

# Tuned for an 8K context window
DEFAULT_LIMIT = 100
MAX_CHARS = 4000
MAX_MATCHES = 30
IGNORE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}


def _is_binary(file_path: Path) -> bool:
    """Quick check for null bytes so we don't dump binary garbage into the LLM."""
    try:
        with file_path.open("rb") as f:
            return b"\x00" in f.read(1024)
    except OSError:
        return True


@mcp.tool()
def read_file(path: str, offset: int = 1, limit: int = DEFAULT_LIMIT) -> str:
    """Read lines from a text file with line numbers. Use offset and limit for large files."""
    try:
        p = Path(path).resolve()
        if not p.exists():
            return f"Error: File not found: {path}"
        if p.is_dir():
            return f"Error: '{path}' is a directory. Use list_directory instead."
        if _is_binary(p):
            return f"Error: '{path}' appears to be a binary file and cannot be read as text."

        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        total_lines = len(lines)

        if total_lines == 0:
            return "(empty file)"

        start = max(0, offset - 1)
        if start >= total_lines:
            return f"Error: offset {offset} is beyond end of file ({total_lines} lines total)."

        end = min(start + max(1, limit), total_lines)

        # Build numbered lines while respecting MAX_CHARS so we never cut mid-line
        output_lines = []
        total_chars = 0
        last_line_shown = start

        for i in range(start, end):
            formatted = f"{i + 1} | {lines[i]}"
            if total_chars + len(formatted) > MAX_CHARS and output_lines:
                break
            output_lines.append(formatted)
            total_chars += len(formatted) + 1
            last_line_shown = i + 1

        result = "\n".join(output_lines)

        if last_line_shown < total_lines:
            result += (
                f"\n\n[Showing lines {start + 1}-{last_line_shown} of {total_lines}. "
                f"Use offset={last_line_shown + 1} to continue.]"
            )
        return result
    except Exception as e:
        return f"Error reading '{path}': {e}"


@mcp.tool()
def list_directory(path: str = ".", max_depth: int = 2) -> str:
    """List files and folders in a directory (ignores .git, node_modules, .venv, etc.)."""
    try:
        root = Path(path).resolve()
        if not root.exists():
            return f"Error: Path not found: {path}"
        if not root.is_dir():
            return f"Error: '{path}' is not a directory."

        entries = []
        max_entries = 100

        def walk(current: Path, depth: int):
            if depth > max_depth or len(entries) >= max_entries:
                return
            try:
                items = sorted(current.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            except PermissionError:
                return

            for item in items:
                if item.name in IGNORE_DIRS:
                    continue
                if len(entries) >= max_entries:
                    break
                indent = "  " * depth
                suffix = "/" if item.is_dir() else ""
                entries.append(f"{indent}{item.name}{suffix}")
                if item.is_dir():
                    walk(item, depth + 1)

        walk(root, 0)
        if not entries:
            return "(empty directory)"

        result = "\n".join(entries)
        if len(entries) >= max_entries:
            result += "\n\n[Output truncated at 100 entries. Pass a more specific subfolder.]"
        return result
    except Exception as e:
        return f"Error listing '{path}': {e}"


@mcp.tool()
def search_code(query: str, path: str = ".") -> str:
    """Search for a text string across files in a directory. Returns file:line: content."""
    if not query.strip():
        return "Error: Search query cannot be empty."

    try:
        root = Path(path).resolve()
        if not root.exists():
            return f"Error: Path not found: {path}"

        matches = []
        query_lower = query.lower()

        for file_path in root.rglob("*"):
            if any(part in IGNORE_DIRS for part in file_path.parts):
                continue
            if not file_path.is_file() or _is_binary(file_path):
                continue

            try:
                rel = file_path.relative_to(root)
                for lineno, line in enumerate(
                    file_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
                ):
                    if query_lower in line.lower():
                        matches.append(f"{rel}:{lineno}: {line.strip()[:120]}")
                        if len(matches) >= MAX_MATCHES:
                            return "\n".join(matches) + f"\n\n[Stopped at {MAX_MATCHES} matches. Narrow your query or path.]"
            except OSError:
                continue

        return "\n".join(matches) if matches else f"No matches found for '{query}'."
    except Exception as e:
        return f"Error searching '{path}': {e}"


if __name__ == "__main__":
    mcp.run()