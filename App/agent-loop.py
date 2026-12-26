
# Standard library imports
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

# FIles Path 

MCP_SERVER = "../mcpServers/utilityServer.py"

load_dotenv()


client = AsyncOpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY"),
)


SystemPrompt = [
    {
        "role" : "system",
        "content" : "You are a helpful terminal agent work on terminals"
    }
]

messages = SystemPrompt 

@sync_handler
def consume_stream(stream,label_printed):
    full_content = []
    calls = []

    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        # If we get the responce compeltey in content without tool calling
        if delta.content:
            if label_printed == False:
                print(" 🤖  LLM Responce : ",end="")
                label_printed = True
            print(delta.content,end="",flush=True)
            full_content.append(delta.content)
        
        # If we get the tool calling in that chunk we added to the dict
        
        for tc in sorted(delta.tool_calls or []):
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
                obj.tc.function.name +=tc.function.name
            if tc.function and tc.function.arguments:
                    obj.function.arguments +=tc.function.arguments
    return "".join(full_content) , calls



@async_handler
async def main():
    async with Client(Path(MCP_SERVER)) as mcpClient:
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
            if user_input.strip().lower() == '/bye':
                print("Have a good day !")
                break
            messages.append({
                "role" : "user",
                "content" : user_input
            })
            responce = await client.chat.completions.create(
                model=os.getenv("MODEL_NAME"),
                messages=messages,
                tools=tools,
            )
            messages.append(responce.choices[0].message)

            
            while(responce.choices[0].message.tool_calls):
                tool_calls = responce.choices[0].message.tool_calls
                for tool in tool_calls:
                    fun = tool.function.name
                    args = json.loads(tool.function.arguments or "{}")
                    
                    result = await mcpClient.call_tool(fun,args)
                    
                    tool_output = "\n".join(
                        block.text for block in result.content
                    )
                    
                    
                    messages.append({
                        "role": "tool",
                        "tool_call_id" : tool.id,
                        "content" : tool_output
                    })
                
                responce = await client.chat.completions.create(
                    model=os.getenv("MODEL_NAME"),
                    messages=messages,
                    tools=tools
                )
            print("Assistant : ",responce.choices[0].message.content)
     
        


if __name__ == '__main__':
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())


    
