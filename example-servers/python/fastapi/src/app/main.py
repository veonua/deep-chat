import os
from fastapi.params import Depends
import httpx
from typing import Any, cast
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response

from openai.types.responses.easy_input_message_param import EasyInputMessageParam

from openai.types.responses import (
    ResponseOutputRefusal,
    ResponseOutputText,
    ResponseOutputMessage,
    ResponseInputItemParam,
)
from openai.types.responses.response_output_text import AnnotationContainerFileCitation

from agents import Agent, Runner, trace

import openai

from app.agent_factory import get_agent


app = FastAPI()

# Allow CORS for all origins, methods, and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Hello Bigger Applications!"}


@app.get("/health", status_code=status.HTTP_200_OK, include_in_schema=False)    
async def health():
    return {"status": "ok"}

def create_chat_body(body, stream=False) -> list[ResponseInputItemParam]:
    # Text messages are stored inside request body using the Deep Chat JSON format:
    # https://deepchat.dev/docs/connect
    chat_body = [
        EasyInputMessageParam(
            role="assistant" if message["role"] == "ai" else message["role"],
            content=message["text"],
        )
        for message in body["messages"]
    ]

    # if stream:
    #    chat_body["stream"] = True
    return chat_body


@app.post("/conversations", status_code=status.HTTP_201_CREATED)
async def new_chat(request: Request, response: Response):
    user_id = request.headers.get("X-UserId")
    if not user_id:
        raise HTTPException(status_code=401, detail="Unauthorized")

    conversation = openai.conversations.create(metadata={"user_id": user_id})

    openai.conversations.retrieve(conversation.id)

    response.headers["Location"] = f"/conversations/{conversation.id}"

    return conversation


@app.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, request: Request):
    auth_token = request.headers.get("X-Auth-Token")
    if not auth_token:
        raise HTTPException(status_code=401, detail="Unauthorized")

    conversation = openai.conversations.retrieve(conversation_id)

    return {"created_at": conversation.created_at, "metadata": conversation.metadata}


@app.post("/conversations/{conversation_id}")
async def agent_chat(
    conversation_id: str, request: Request, agent: Agent = Depends(get_agent)
):
    host = request.headers.get("Host", "def_localhost:8000")
    request_host = str(request.url.hostname) + (
        f":{request.url.port}" if request.url.port else ""
    )
    group_id = conversation_id[-8:]

    print(f"Request Host: {request_host} Host: {host}")
    print(f"Group ID: {group_id}")

    if not agent.mcp_servers[0].session:
        await agent.mcp_servers[0].connect()
        print("Connected to MCP Context7")

    with trace(workflow_name="Approver-Agent", group_id=group_id):
        body = await request.json()

        chat_body = create_chat_body(body)

        result = await Runner.run(agent, chat_body, conversation_id=conversation_id)

        files = []
        for item in result.new_items:
            if (
                item.type == "message_output_item"
                and isinstance(item.raw_item, ResponseOutputMessage)
                and item.raw_item.status == "completed"
                and (content_item := item.raw_item.content[0])
            ):
                if isinstance(content_item, ResponseOutputText):
                    if len(content_item.annotations) > 0 and isinstance(
                        content_item.annotations[0], AnnotationContainerFileCitation
                    ):
                        ann = content_item.annotations[0]

                        file = {
                            "src": f"http://{host}/containers/{ann.container_id}/files/{ann.file_id}",
                            "type": "image",
                        }
                        files.append(file)
                elif isinstance(content_item, ResponseOutputRefusal):
                    refusal_item = cast(Any, content_item)
                    regular_content = refusal_item.refusal
                    print(f"Refusal content: {regular_content}")

        if files:
            return [
                {"files": files, "role": "ai"},
                {"text": result.final_output, "role": "ai"},
            ]

        return {"text": result.final_output}


@app.get("/containers/{container_id}/files/{file_id}")
async def proxy_container_file(container_id: str, file_id: str):
    """Proxy to OpenAI Containers API to fetch file content.

    Forwards the request to:
      https://api.openai.com/v1/containers/{container_id}/files/{file_id}/content

    Uses the API key from environment variable OPENAI_API_KEY.
    Streams the upstream response back to the client and preserves common headers.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500, detail="OPENAI_API_KEY not set in environment"
        )

    upstream_url = (
        f"https://api.openai.com/v1/containers/{container_id}/files/{file_id}/content"
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            upstream_resp = await client.get(upstream_url, headers=headers)

            # Prepare headers to return to the client (keep content-type/length/disposition)
            resp_headers = {}
            for h in ("content-type", "content-length", "content-disposition"):
                if h in upstream_resp.headers:
                    resp_headers[h] = upstream_resp.headers[h]

            # If upstream returned an error status, propagate the status and body
            if upstream_resp.status_code >= 400:
                return Response(
                    content=upstream_resp.content,
                    status_code=upstream_resp.status_code,
                    media_type=upstream_resp.headers.get("content-type"),
                )

            # Stream the response body back to the client
            return StreamingResponse(
                upstream_resp.aiter_bytes(),
                status_code=upstream_resp.status_code,
                headers=resp_headers,
            )

    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Error contacting upstream: {exc}")
