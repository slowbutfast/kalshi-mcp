#!/usr/bin/env python3
"""
CLI Client for testing and querying the Tennis MCP Server.
Supports both direct Python execution (fast debugging) and subprocess JSON-RPC piping (standard compliance),
while providing a conversational natural language terminal powered by Anthropic or Google Gemini APIs.
"""

import sys
import os
import json
import argparse
import traceback
import asyncio
import concurrent.futures

# Load environment variables from .env if available, with manual fallback
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Safe manual fallback parser if python-dotenv is not installed
if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("GEMINI_API_KEY"):
    for env_path in [".env", "../.env"]:
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        parts = line.split("=", 1)
                        if len(parts) == 2:
                            k, v = parts[0].strip(), parts[1].strip().strip("'").strip('"')
                            os.environ[k] = v


# ANSI Escape Sequences for Premium Styling
CLR_HEADER = "\033[95m"  # Light Magenta
CLR_CYAN = "\033[96m"    # Cyan
CLR_GREEN = "\033[92m"   # Light Green
CLR_YELLOW = "\033[93m"  # Light Yellow
CLR_RED = "\033[91m"     # Light Red
CLR_BOLD = "\033[1m"     # Bold
CLR_RESET = "\033[0m"    # Reset


def run_sync(coro):
    """Robust helper to run async coroutines synchronously from any environment (including Jupyter/running loop)."""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    if loop.is_running():
        # Run in a separate thread to prevent "Event loop is already running" error
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(lambda: asyncio.run(coro))
            return future.result()
    else:
        return loop.run_until_complete(coro)


import threading

class MCPServerSubprocessClient:
    """Client that communicates with the MCP server via subprocess using the official MCP SDK.
    Runs on a dedicated background thread to prevent asyncio loop clashes in Jupyter/IPython.
    """
    def __init__(self, server_path="src/mcp_server.py"):
        self.server_path = server_path
        self._loop = None
        self._thread = None
        self.session = None
        self._client_context = None
        self._session_context = None

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def start(self):
        """Spawns the MCP server subprocess and does initialize handshake on a background thread."""
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        
        future = asyncio.run_coroutine_threadsafe(self._async_start(), self._loop)
        future.result()

    async def _async_start(self):
        from mcp.client.stdio import stdio_client, StdioServerParameters
        from mcp import ClientSession
        
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[self.server_path],
            env=os.environ.copy()
        )
        
        self._client_context = stdio_client(server_params)
        read, write = await self._client_context.__aenter__()
        
        self._session_context = ClientSession(read, write)
        self.session = await self._session_context.__aenter__()
        
        await self.session.initialize()

    def list_tools(self):
        """Lists available tools from the server using the background loop."""
        if not self._loop:
            raise RuntimeError("Client not started.")
        future = asyncio.run_coroutine_threadsafe(self._async_list_tools(), self._loop)
        return future.result()

    async def _async_list_tools(self):
        tools_list_result = await self.session.list_tools()
        tools = []
        for t in tools_list_result.tools:
            tools.append({
                "name": t.name,
                "description": t.description,
                "inputSchema": t.inputSchema
            })
        return tools

    def call_tool(self, name, arguments):
        """Calls a tool with arguments using the background loop."""
        if not self._loop:
            raise RuntimeError("Client not started.")
        future = asyncio.run_coroutine_threadsafe(self._async_call_tool(name, arguments), self._loop)
        return future.result()

    async def _async_call_tool(self, name, arguments):
        call_result = await self.session.call_tool(name, arguments)
        content_list = []
        for c in call_result.content:
            content_list.append({
                "type": getattr(c, "type", "text"),
                "text": getattr(c, "text", "")
            })
        return content_list

    def stop(self):
        """Safely shuts down the background loop and closes context streams."""
        if self._loop:
            future = asyncio.run_coroutine_threadsafe(self._async_stop(), self._loop)
            try:
                future.result()
            except Exception:
                pass
            
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=1.0)
            self._loop = None
            self._thread = None

    async def _async_stop(self):
        if self._session_context:
            try:
                await self._session_context.__aexit__(None, None, None)
            except Exception:
                pass
            self._session_context = None
            self.session = None
        if self._client_context:
            try:
                await self._client_context.__aexit__(None, None, None)
            except Exception:
                pass
            self._client_context = None


class MCPServerDirectClient:
    """Client that communicates with the MCP server in-process for speed."""
    def __init__(self):
        sys.path.append(".")
        from src.mcp_server import mcp
        self.server = mcp

    def start(self):
        pass

    def list_tools(self):
        """Lists available tools from the FastMCP registry in-process."""
        tools_list = run_sync(self.server.list_tools())
        tools = []
        for t in tools_list:
            tools.append({
                "name": t.name,
                "description": t.description,
                "inputSchema": t.inputSchema
            })
        return tools

    def call_tool(self, name, arguments):
        """Executes tool function inside the in-process registry."""
        call_result = run_sync(self.server.call_tool(name, arguments))
        
        # In FastMCP, calling tools in-process returns a tuple: (list of Content objects, dict output)
        content_objects = call_result[0]
        content_list = []
        for c in content_objects:
            content_list.append({
                "type": getattr(c, "type", "text"),
                "text": getattr(c, "text", "")
            })
        return content_list

    def stop(self):
        pass


def run_nlp_query_anthropic(query_text, mcp_client, api_key):
    """Executes local MCP agent loop using Anthropic Messages API."""
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    
    # 1. Fetch available tools from our MCP client
    mcp_tools = mcp_client.list_tools()
    
    # 2. Map MCP schemas to Anthropic tools parameter specs
    anthropic_tools = []
    for t in mcp_tools:
        anthropic_tools.append({
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["inputSchema"]
        })
        
    system_instruction = (
        "You are a professional tennis betting analyst and ML model auditor. "
        "Your role is to answer queries using the local tennis prediction tools. "
        "Format ELO details, probability distributions, calibration metrics, and edge "
        "evaluations in structured and clean Markdown tables wherever possible. "
        "State prices in cents (e.g. 40c implied probability) and represent true probability splits clearly. "
        "Do not use or output any emojis, graphics, or pictorial icons under any circumstances. Keep the tables and descriptions strictly text-based and professional."
    )
    
    print(f"{CLR_YELLOW}Sending query to Claude (Anthropic)...{CLR_RESET}")
    
    # 3. Request initial model assessment
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=4000,
        system=system_instruction,
        messages=[{"role": "user", "content": query_text}],
        tools=anthropic_tools
    )
    
    # 4. If the model wants to call tools, execute them locally and feed responses back
    if message.stop_reason == "tool_use":
        tool_calls = [c for c in message.content if c.type == "tool_use"]
        
        # Build tool results content list
        tool_results = []
        for tc in tool_calls:
            print(f"{CLR_GREEN}Claude requested Tool Call:{CLR_RESET} {CLR_CYAN}{tc.name}{CLR_RESET}({json.dumps(tc.input)})")
            try:
                # Call local MCP tool handler
                mcp_result = mcp_client.call_tool(tc.name, tc.input)
                result_text = mcp_result[0]["text"]
                
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": result_text
                })
            except Exception as e:
                print(f"{CLR_RED}Tool execution error:{CLR_RESET} {e}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps({"error": str(e)}),
                    "is_error": True
                })
                
        # 5. Return tool outputs back to LLM to formulate the final answer
        print(f"{CLR_YELLOW}Feeding tool outputs back to Claude for analysis...{CLR_RESET}")
        final_message = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4000,
            system=system_instruction,
            messages=[
                {"role": "user", "content": query_text},
                {"role": "assistant", "content": message.content},
                {"role": "user", "content": tool_results}
            ],
            tools=anthropic_tools
        )
        return final_message.content[0].text
    else:
        return message.content[0].text


def strip_default_from_schema(schema):
    """Recursively removes the 'default' and 'title' keys from JSON Schema dictionaries as Gemini's protobuf schema doesn't support them."""
    if not isinstance(schema, dict):
        return schema
    res = {}
    for k, v in schema.items():
        if k in ("default", "title"):
            continue
        if isinstance(v, dict):
            res[k] = strip_default_from_schema(v)
        elif isinstance(v, list):
            res[k] = [strip_default_from_schema(item) if isinstance(item, dict) else item for item in v]
        else:
            res[k] = v
    return res


def run_nlp_query_gemini(query_text, mcp_client, api_key):
    """Executes local MCP agent loop using Google Gemini API with the new google-genai SDK."""
    from google import genai
    from google.genai import types
    
    client = genai.Client(api_key=api_key)
    mcp_tools = mcp_client.list_tools()
    
    # Prepare system instruction
    system_instruction = (
        "You are a professional tennis betting analyst and ML model auditor. "
        "Your role is to answer queries using the local tennis prediction tools. "
        "Format ELO details, probability distributions, calibration metrics, and edge "
        "evaluations in structured and clean Markdown tables wherever possible. "
        "State prices in cents (e.g. 40c implied probability) and represent true probability splits clearly. "
        "Do not use or output any emojis, graphics, or pictorial icons under any circumstances. Keep the tables and descriptions strictly text-based and professional."
    )
    
    # Let's write a simple tool declaration wrapper
    declarations = []
    for t in mcp_tools:
        # Convert JSON schema to Gemini expected types and strip unsupported default fields
        clean_schema = strip_default_from_schema(t["inputSchema"])
        declarations.append(types.FunctionDeclaration(
            name=t["name"],
            description=t["description"],
            parameters=clean_schema
        ))

    # Configure content generation config with disabled automatic function calling so we can execute tools through MCP
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[types.Tool(function_declarations=declarations)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
    )
    
    print(f"{CLR_YELLOW}Sending query to Gemini...{CLR_RESET}")
    chat = client.chats.create(model='gemini-2.5-flash', config=config)
    response = chat.send_message(query_text)
    
    # Check if Gemini wants to call a function
    if response.function_calls:
        tool_results_parts = []
        for fc in response.function_calls:
            # Re-construct arguments dict from Gemini structure
            args = {k: v for k, v in fc.args.items()}
            print(f"{CLR_GREEN}Gemini requested Tool Call:{CLR_RESET} {CLR_CYAN}{fc.name}{CLR_RESET}({json.dumps(args)})")
            
            try:
                mcp_res = mcp_client.call_tool(fc.name, args)
                result_text = mcp_res[0]["text"]
            except Exception as e:
                print(f"{CLR_RED}Tool execution error:{CLR_RESET} {e}")
                result_text = json.dumps({"error": str(e)})
                
            # Prepare Function Response Part in the new SDK
            part = types.Part.from_function_response(
                name=fc.name,
                response={"result": result_text}
            )
            tool_results_parts.append(part)
            
        # Send results back to active chat session
        print(f"{CLR_YELLOW}Feeding tool outputs back to Gemini for analysis...{CLR_RESET}")
        final_response = chat.send_message(tool_results_parts)
        return final_response.text
        
    return response.text


def run_nlp_query(query_text, mcp_client):
    """General conversational router that handles credentials loading and triggers active LLM client."""
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    
    # Filter out empty strings, default placeholders, or unconfigured keys
    if anthropic_key and (anthropic_key.strip() == "" or "your_" in anthropic_key or "placeholder" in anthropic_key.lower()):
        anthropic_key = None
    if gemini_key and (gemini_key.strip() == "" or "your_" in gemini_key or "placeholder" in gemini_key.lower()):
        gemini_key = None
        
    if not (anthropic_key or gemini_key):
        print(f"\n{CLR_RED}{CLR_BOLD}Error: No Valid API Keys Found!{CLR_RESET}")
        print(f"Please define {CLR_CYAN}ANTHROPIC_API_KEY{CLR_RESET} or {CLR_CYAN}GEMINI_API_KEY{CLR_RESET} inside your {CLR_CYAN}.env{CLR_RESET} file.\n")
        return None
        
    try:
        if anthropic_key:
            # Default to Anthropic Sonnet 3.5 if key is present
            res = run_nlp_query_anthropic(query_text, mcp_client, anthropic_key)
        else:
            # Fallback to Gemini if only Gemini key is present
            res = run_nlp_query_gemini(query_text, mcp_client, gemini_key)
            
        return res

    except Exception as e:
        print(f"{CLR_RED}Orchestrator error:{CLR_RESET} {e}")
        traceback.print_exc()
        return None


def run_conversational_terminal(mcp_client):
    """Starts the conversational natural language REPL in the terminal."""
    print(f"\n{CLR_HEADER}{CLR_BOLD}==================================================================={CLR_RESET}")
    print(f"{CLR_HEADER}{CLR_BOLD}              TENNIS MCP CONVERSATIONAL TERMINAL                   {CLR_RESET}")
    print(f"{CLR_HEADER}{CLR_BOLD}==================================================================={CLR_RESET}")
    print(f"Query your ML tennis model and ELO stats naturally! Type {CLR_CYAN}q{CLR_RESET} or {CLR_CYAN}exit{CLR_RESET} to quit.")
    
    # Audit active provider
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if anthropic_key and (anthropic_key.strip() == "" or "your_" in anthropic_key or "placeholder" in anthropic_key.lower()):
        anthropic_key = None
    if gemini_key and (gemini_key.strip() == "" or "your_" in gemini_key or "placeholder" in gemini_key.lower()):
        gemini_key = None
        
    if anthropic_key:
        print(f"Active NLP Provider: {CLR_GREEN}Anthropic Claude (Sonnet 3.5){CLR_RESET}")
    elif gemini_key:
        print(f"Active NLP Provider: {CLR_GREEN}Google Gemini (1.5 Pro){CLR_RESET}")
    else:
        print(f"Active NLP Provider: {CLR_RED}None (Credentials missing in .env!){CLR_RESET}")

    print("-" * 67 + "\n")
    
    while True:
        try:
            user_input = input(f"{CLR_BOLD}tennis-bot>{CLR_RESET} ").strip()
            if not user_input:
                continue
            if user_input.lower() in ('q', 'quit', 'exit'):
                print(f"\n{CLR_YELLOW}Exiting conversational terminal. Goodbye!{CLR_RESET}")
                break
                
            response = run_nlp_query(user_input, mcp_client)
            if response:
                print(f"\n{CLR_BOLD}Response:{CLR_RESET}\n{response}\n")
            print("-" * 67 + "\n")
        except KeyboardInterrupt:
            print(f"\n{CLR_YELLOW}Exiting cleanly. Goodbye!{CLR_RESET}")
            break
        except Exception as e:
            print(f"\n{CLR_RED}Error during query execution: {e}{CLR_RESET}\n")


def main():
    parser = argparse.ArgumentParser(description="Tennis MCP Conversational NLP Terminal Client")
    parser.add_argument("--query", type=str, help="Submit a single natural language query and exit immediately.")
    parser.add_argument("--direct", action="store_true", help="Queries the server directly in-process via python module imports (default uses subprocess pipes to test actual MCP transport protocol).")
    args = parser.parse_args()

    # Determine transport model
    if args.direct:
        print(f"{CLR_YELLOW}Running in Direct Mode (In-Process Python Class dispatch){CLR_RESET}")
        client = MCPServerDirectClient()
    else:
        print(f"{CLR_YELLOW}Running in Protocol Compliance Mode (Subprocess Stdin/Stdout JSON-RPC){CLR_RESET}")
        client = MCPServerSubprocessClient()

    try:
        client.start()
        if args.query:
            response = run_nlp_query(args.query, client)
            if response:
                print(f"\n{CLR_BOLD}Response:{CLR_RESET}\n{response}\n")
        else:
            run_conversational_terminal(client)
    except KeyboardInterrupt:
        print(f"\n{CLR_YELLOW}Exiting cleanly. Goodbye!{CLR_RESET}")
    finally:
        client.stop()

if __name__ == "__main__":
    main()
