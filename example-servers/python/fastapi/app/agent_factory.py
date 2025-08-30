import os
from typing import Dict, Tuple, Optional
from fastapi import Request, HTTPException, status
from openai.types.shared import Reasoning
from agents import Agent, CodeInterpreterTool, ModelSettings, StopAtTools
from agents.mcp.server import (
    MCPServer,
    MCPServerStreamableHttp,
    MCPServerStreamableHttpParams,
)

from openai.types.responses.tool_param import (
    CodeInterpreter,
    CodeInterpreterContainerCodeInterpreterToolAuto,
)


# Simple in-memory cache so each (user_id, auth) pair gets a stable Agent instance
_AGENT_CACHE: Dict[Tuple[str, str], Agent] = {}


def _build_mcp_servers(user_id: str, auth_header: Optional[str]) -> list[MCPServer]:
    """
    Build MCP server list with per-request headers (Authorization and X-UserId).
    """
    url = "https://mcp.context7.com/mcp"
    headers = {}

    # Forward user identity and auth to MCPs
    if user_id:
        headers["X-UserId"] = user_id
    if auth_header:
        headers["Authorization"] = auth_header

    params = MCPServerStreamableHttpParams(url=url, headers=headers)
    return [MCPServerStreamableHttp(params=params, cache_tools_list=True)]


def get_agent(request: Request) -> Agent:
    """
    FastAPI dependency that returns an Agent unique per user-id and forwards
    Authorization to MCP servers.
    """
    user_id = request.headers.get("X-UserId")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
        )

    # Support both correct and misspelled headers just in case
    auth = request.headers.get("Authorization") or ""

    cache_key = (user_id, auth)
    if cache_key in _AGENT_CACHE:
        return _AGENT_CACHE[cache_key]

    mcp_servers = _build_mcp_servers(user_id, auth or None)

    model = os.getenv("OPENAI_MODEL", "gpt-4o")

    if model == "gpt-5":
        model_settings = ModelSettings(
            reasoning=Reasoning(effort="low"),
            verbosity="low",
        )
    else:
        model_settings = ModelSettings(
            verbosity="medium",
        )

    agent = Agent(
        name=f"Assistant-{user_id}",
        instructions="You are a helpful assistant",
        model=model,
        model_settings=model_settings,
        tools=[
            CodeInterpreterTool(
                tool_config=CodeInterpreter(
                    container=CodeInterpreterContainerCodeInterpreterToolAuto(
                        type="auto"
                    ),
                    type="code_interpreter",
                )
            )
        ],
        tool_use_behavior=StopAtTools(
            stop_at_tool_names=["get_device_status", "get_hub_time"]
        ),
        mcp_servers=mcp_servers,
    )

    _AGENT_CACHE[cache_key] = agent
    return agent
