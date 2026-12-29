
# Standard library imports

from numpy import sort
from types import SimpleNamespace
import os
import asyncio
from datetime import datetime
from pathlib import Path
import sys
import json

#Third party library import 
from openai import AsyncOpenAI
from dotenv import load_dotenv
from fastmcp import Client

#Local modules
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

# Local modules
from Utility.async_handler import async_handler
from Utility.syncHandler import sync_handler
from Utility.session_store import SessionStore
from Utility.context_manager import fit_to_budget
from Utility.memory_store import VectorMemoryStore


load_dotenv(ROOT_DIR / ".env")



# 2. Parse flags and switch working directory if a folder path was passed
resume_mode = "--resume" in sys.argv


path_args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]

if path_args:
    target_dir = Path(path_args[0]).resolve()
    if not target_dir.is_dir():
        print(f"Error: '{target_dir}' is not a valid directory.")
        sys.exit(1)
    os.chdir(target_dir)

memory = VectorMemoryStore()



# FIles Path 

config = {
    "mcpServers": {
        "read": {
            "command": sys.executable,
            "args": [str(ROOT_DIR / "mcpServers" / "readServer.py")],
            "cwd" : os.getcwd()
        },
        "write": {
            "command": sys.executable,
            "args": [str(ROOT_DIR / "mcpServers" / "writeServer.py")],
            "cwd" : os.getcwd()
        },
        "edit": {
            "command": sys.executable,
            "args": [str(ROOT_DIR / "mcpServers" / "editServer.py")],
            "cwd" : os.getcwd()
        },
        "bash": {
            "command": sys.executable,
            "args": [str(ROOT_DIR / "mcpServers" / "bashServer.py")],
            "cwd" : os.getcwd()
        },
    }
}

GATED_TOOLS = {
    "write_write_file",
    "edit_edit_file",
    "bash_run_bash",
}

client = AsyncOpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY"),
)




SystemPrompt = [
    {
        "role": "system",
        "content": (
            f"You are a terminal coding agent. "
            f"Working directory: {os.getcwd()}. OS: {sys.platform}.\n"
            "Rules:\n"
            "- Use read tools to inspect files before editing.\n"
            "- Prefer edit_file over write_file for small changes to existing files.\n"
            "- run_bash is non-interactive (no stdin). NEVER run commands that wait for user input "
            "(e.g., `python` with no file, `git commit` without `-m`, `npm init` without `-y`, or `vim`). "
            "Always pass non-interactive flags (`-y`, `-m`, `--yes`, etc.)."
        ),
    }
]


    

if resume_mode:
    store = SessionStore.resume_latest()
    messages = store.load()
    if not messages:
        messages = SystemPrompt
        store.append(message=messages[0])
    print(f"Resumed session: {store.session_id} ({len(messages)} messages)")
else:
    store = SessionStore()
    messages = SystemPrompt
    store.append(messages[0])


def add_message(msg : dict):
    messages.append(msg)
    store.append(msg)

def confirm_tool_call(fun: str, args: dict) -> bool:
    print(f"\n[Approval Required] Tool: {fun}")
    for key, value in args.items():
        preview = str(value)
        if len(preview) > 200:
            preview = preview[:200] + "... [truncated]"
        print(f"  {key}: {preview}")

    choice = input("Allow this action? [y/N]: ").strip().lower()
    return choice == "y"


@async_handler
async def consume_stream(stream,label_printed):
    full_content = []
    calls = {}

    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        # If we get the responce compeltey in content without tool calling
        if delta.content:
            if label_printed == False:
                print("Assistant : ",end="")
                label_printed = True
            print(delta.content,end="",flush=True)
            full_content.append(delta.content)
        
        # If we get the tool calling in that chunk we added to the dict
        
        for tc in delta.tool_calls or []:
            obj = calls.setdefault(
                    tc.index,
                    SimpleNamespace(
                        id = None,
                        function = SimpleNamespace(
                            name = "",
                            arguments = ""
                        )
                    )
                )
            if tc.id:
                obj.id = tc.id
            if tc.function and tc.function.name:
                obj.function.name +=tc.function.name
            if tc.function and tc.function.arguments:
                obj.function.arguments +=tc.function.arguments
    return "".join(full_content) , calls



@async_handler
async def main():
    global last_saved_idx
    last_saved_idx = 1
    async with Client(config) as mcpClient:
        global messages
        mcp_tools = await mcpClient.list_tools()
        tools = [{
            "type" : "function",
            "function" : {
                "name" : tool.name,
                "description" : tool.description,
                "parameters" : tool.input_schema
            },
        } for tool in mcp_tools]
        
        while True:
            user_input = input("Onkar : ")

            if user_input.strip().lower() == '/remember':
                last_saved_idx = await memory.save_session(
                    messages,client,start_idx = last_saved_idx
                )
                print("Session summarized and saved to memory.")
                continue

            if user_input.strip().lower() == '/bye':
                print("Have a good day !")
                await memory.save_session(
                    messages, client, start_idx=last_saved_idx
                )
                print("Session summarized and saved to memory.")
                print("Have a good day!")
                break
            
            hits = memory.search(user_input)
            transcript = "\n".join(str(content) for content in hits)    
            if hits:
                add_message({
                    "role" : "user",
                    "content" : f"<long_term_memory>{ transcript} </long_term_memory>"
                })            
            add_message({
                "role" : "user",
                "content" : user_input
            })
            
            label_printed = False
            trimmed = await fit_to_budget(messages,client)
            if trimmed is not messages:
                messages[:] = trimmed
                store.rewrite(messages)
            
            responce = await client.chat.completions.create(
                model=os.getenv("MODEL_NAME"),
                messages=messages,
                tools=tools,
                stream=True
            )
            
            full_content , tool_calls = await consume_stream(responce,label_printed)

            """ If we get the calls we have to append this calls to the context window """
            while tool_calls:
                full_call_info = []
                for index , tc in sorted(tool_calls.items()):
                    full_call_info.append({
                        "id" : tc.id,
                        "type" : "function",
                        "function" : {
                            "name" : tc.function.name,
                            "arguments" : tc.function.arguments
                        } 
                    })
                add_message({
                    "role" : "assistant",
                    "tool_calls" : full_call_info 
                })

                """ Now we can calcuate the result of each tool call and send to the llm through context window """

                for index , tool in sorted(tool_calls.items()):
                    fun = tool.function.name
                    try:
                        args = json.loads(tool.function.arguments or "{}")
                    except json.JSONDecodeError as e:
                        add_message({
                            "role": "tool",
                            "tool_call_id": tool.id,
                            "content": f"Error: Invalid JSON arguments: {e}",
                        })
                        continue

                    # Gate dangerous tools before execution
                    if fun in GATED_TOOLS and not confirm_tool_call(fun, args):
                        add_message({
                            "role": "tool",
                            "tool_call_id": tool.id,
                            "content": "User denied this action. Do not retry unless the user asks.",
                        })
                        continue

                    try:
                        result = await mcpClient.call_tool(fun, args)
                        tool_output = "\n".join(block.text for block in result.content)
                    except Exception as e:
                        tool_output = f"Tool execution error: {e}"
                    

                    add_message({
                        "role": "tool",
                        "tool_call_id" : tool.id,
                        "content" : tool_output
                    })

                trimmed = await fit_to_budget(messages,client)
                if trimmed is not messages:
                    messages = trimmed
                    store.rewrite(messages)
                
                responce = await client.chat.completions.create(
                    model=os.getenv("MODEL_NAME"),
                    messages=messages,
                    tools=tools,
                    stream=True
                )
                full_content , tool_calls = await consume_stream(responce,label_printed)

            if full_content:
                add_message({
                    "role" : "assistant",
                    "content" : full_content
                })

            print()

     
def cli():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())


if __name__ == "__main__":
    cli()

    
