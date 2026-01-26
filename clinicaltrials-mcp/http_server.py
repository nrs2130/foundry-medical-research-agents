"""
ClinicalTrials.gov MCP HTTP Server for Azure AI Foundry

This server provides an HTTP wrapper around ClinicalTrials.gov API
for use with AI Foundry's MCP tool integration.
"""
import os
import json
import asyncio
import uuid
import httpx
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn

app = FastAPI(title="ClinicalTrials.gov MCP Server")

# Global message queue for root SSE
root_message_queue = None

# SSE session storage for MCP connections
sse_sessions = {}

# ClinicalTrials.gov API base URL
CTGOV_API_BASE = "https://clinicaltrials.gov/api/v2"

# Tool definitions for MCP
TOOLS = [
    {
        "name": "search_clinical_trials",
        "description": "Search for clinical trials on ClinicalTrials.gov. Returns a list of trials matching the query criteria.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query (condition, intervention, keyword, etc.)"
                },
                "condition": {
                    "type": "string",
                    "description": "Disease or condition being studied"
                },
                "intervention": {
                    "type": "string",
                    "description": "Drug, procedure, or other intervention"
                },
                "status": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Trial status filter: RECRUITING, COMPLETED, ACTIVE_NOT_RECRUITING, etc."
                },
                "phase": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Trial phase: PHASE1, PHASE2, PHASE3, PHASE4, NA"
                },
                "location": {
                    "type": "string",
                    "description": "Country or location filter"
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default 10, max 100)",
                    "default": 10
                }
            },
            "required": []
        }
    },
    {
        "name": "get_study_details",
        "description": "Get detailed information about a specific clinical trial by its NCT ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nct_id": {
                    "type": "string",
                    "description": "The NCT identifier (e.g., NCT01234567)"
                }
            },
            "required": ["nct_id"]
        }
    },
    {
        "name": "get_study_locations",
        "description": "Get location/site information for a clinical trial.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nct_id": {
                    "type": "string",
                    "description": "The NCT identifier (e.g., NCT01234567)"
                }
            },
            "required": ["nct_id"]
        }
    },
    {
        "name": "get_eligibility_criteria",
        "description": "Get eligibility criteria (inclusion/exclusion) for a clinical trial.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nct_id": {
                    "type": "string",
                    "description": "The NCT identifier (e.g., NCT01234567)"
                }
            },
            "required": ["nct_id"]
        }
    },
    {
        "name": "search_by_sponsor",
        "description": "Search clinical trials by sponsor or collaborator organization.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sponsor": {
                    "type": "string",
                    "description": "Sponsor or collaborator organization name"
                },
                "status": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Trial status filter"
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results (default 10)",
                    "default": 10
                }
            },
            "required": ["sponsor"]
        }
    },
    {
        "name": "get_trial_statistics",
        "description": "Get statistics about clinical trials (total counts, field value distributions).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "field": {
                    "type": "string",
                    "description": "Field to get statistics for: OverallStatus, Phase, StudyType, etc."
                }
            },
            "required": []
        }
    }
]


async def search_clinical_trials(args: dict) -> dict:
    """Search for clinical trials."""
    params = {"format": "json"}
    
    # Build query
    query_parts = []
    if args.get("query"):
        query_parts.append(args["query"])
    if args.get("condition"):
        query_parts.append(f"AREA[Condition]{args['condition']}")
    if args.get("intervention"):
        query_parts.append(f"AREA[Intervention]{args['intervention']}")
    if args.get("location"):
        query_parts.append(f"AREA[LocationCountry]{args['location']}")
    
    if query_parts:
        params["query.term"] = " AND ".join(query_parts)
    
    # Status filter
    if args.get("status"):
        params["filter.overallStatus"] = ",".join(args["status"])
    
    # Phase filter
    if args.get("phase"):
        params["filter.phase"] = ",".join(args["phase"])
    
    # Limit results
    max_results = min(args.get("max_results", 10), 100)
    params["pageSize"] = max_results
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{CTGOV_API_BASE}/studies", params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()
    
    # Format results
    studies = data.get("studies", [])
    results = []
    for study in studies:
        proto = study.get("protocolSection", {})
        ident = proto.get("identificationModule", {})
        status_mod = proto.get("statusModule", {})
        design = proto.get("designModule", {})
        
        results.append({
            "nctId": ident.get("nctId"),
            "title": ident.get("briefTitle"),
            "status": status_mod.get("overallStatus"),
            "phase": design.get("phases", []),
            "studyType": design.get("studyType"),
            "startDate": status_mod.get("startDateStruct", {}).get("date"),
            "completionDate": status_mod.get("completionDateStruct", {}).get("date")
        })
    
    return {
        "totalCount": data.get("totalCount", 0),
        "studies": results
    }


async def get_study_details(args: dict) -> dict:
    """Get detailed study information."""
    nct_id = args["nct_id"].upper()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{CTGOV_API_BASE}/studies/{nct_id}", timeout=30.0)
        response.raise_for_status()
        data = response.json()
    
    proto = data.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    status_mod = proto.get("statusModule", {})
    desc = proto.get("descriptionModule", {})
    design = proto.get("designModule", {})
    arms = proto.get("armsInterventionsModule", {})
    outcomes = proto.get("outcomesModule", {})
    contacts = proto.get("contactsLocationsModule", {})
    sponsor = proto.get("sponsorCollaboratorsModule", {})
    
    return {
        "nctId": ident.get("nctId"),
        "title": ident.get("officialTitle") or ident.get("briefTitle"),
        "briefTitle": ident.get("briefTitle"),
        "status": status_mod.get("overallStatus"),
        "phase": design.get("phases", []),
        "studyType": design.get("studyType"),
        "briefSummary": desc.get("briefSummary"),
        "detailedDescription": desc.get("detailedDescription"),
        "conditions": proto.get("conditionsModule", {}).get("conditions", []),
        "interventions": arms.get("interventions", []),
        "primaryOutcomes": outcomes.get("primaryOutcomes", []),
        "secondaryOutcomes": outcomes.get("secondaryOutcomes", []),
        "sponsor": sponsor.get("leadSponsor", {}),
        "collaborators": sponsor.get("collaborators", []),
        "enrollment": design.get("enrollmentInfo", {}),
        "startDate": status_mod.get("startDateStruct", {}).get("date"),
        "completionDate": status_mod.get("completionDateStruct", {}).get("date")
    }


async def get_study_locations(args: dict) -> dict:
    """Get study location information."""
    nct_id = args["nct_id"].upper()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{CTGOV_API_BASE}/studies/{nct_id}", timeout=30.0)
        response.raise_for_status()
        data = response.json()
    
    proto = data.get("protocolSection", {})
    contacts = proto.get("contactsLocationsModule", {})
    locations = contacts.get("locations", [])
    
    formatted_locations = []
    for loc in locations:
        formatted_locations.append({
            "facility": loc.get("facility"),
            "city": loc.get("city"),
            "state": loc.get("state"),
            "country": loc.get("country"),
            "status": loc.get("status"),
            "contacts": loc.get("contacts", [])
        })
    
    return {
        "nctId": nct_id,
        "totalLocations": len(formatted_locations),
        "locations": formatted_locations
    }


async def get_eligibility_criteria(args: dict) -> dict:
    """Get eligibility criteria for a study."""
    nct_id = args["nct_id"].upper()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{CTGOV_API_BASE}/studies/{nct_id}", timeout=30.0)
        response.raise_for_status()
        data = response.json()
    
    proto = data.get("protocolSection", {})
    eligibility = proto.get("eligibilityModule", {})
    
    return {
        "nctId": nct_id,
        "eligibilityCriteria": eligibility.get("eligibilityCriteria"),
        "healthyVolunteers": eligibility.get("healthyVolunteers"),
        "sex": eligibility.get("sex"),
        "minimumAge": eligibility.get("minimumAge"),
        "maximumAge": eligibility.get("maximumAge"),
        "stdAges": eligibility.get("stdAges", [])
    }


async def search_by_sponsor(args: dict) -> dict:
    """Search trials by sponsor."""
    params = {
        "format": "json",
        "query.spons": args["sponsor"],
        "pageSize": min(args.get("max_results", 10), 100)
    }
    
    if args.get("status"):
        params["filter.overallStatus"] = ",".join(args["status"])
    
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{CTGOV_API_BASE}/studies", params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()
    
    studies = data.get("studies", [])
    results = []
    for study in studies:
        proto = study.get("protocolSection", {})
        ident = proto.get("identificationModule", {})
        status_mod = proto.get("statusModule", {})
        sponsor = proto.get("sponsorCollaboratorsModule", {})
        
        results.append({
            "nctId": ident.get("nctId"),
            "title": ident.get("briefTitle"),
            "status": status_mod.get("overallStatus"),
            "sponsor": sponsor.get("leadSponsor", {}).get("name")
        })
    
    return {
        "totalCount": data.get("totalCount", 0),
        "studies": results
    }


async def get_trial_statistics(args: dict) -> dict:
    """Get trial statistics."""
    field = args.get("field", "OverallStatus")
    
    async with httpx.AsyncClient() as client:
        # Get field value counts
        response = await client.get(
            f"{CTGOV_API_BASE}/stats/field/values",
            params={"field": field},
            timeout=30.0
        )
        response.raise_for_status()
        values_data = response.json()
        
        # Get total size
        size_response = await client.get(f"{CTGOV_API_BASE}/stats/size", timeout=30.0)
        size_response.raise_for_status()
        size_data = size_response.json()
    
    return {
        "field": field,
        "totalStudies": size_data.get("totalCount"),
        "values": values_data
    }


# Tool dispatcher
TOOL_HANDLERS = {
    "search_clinical_trials": search_clinical_trials,
    "get_study_details": get_study_details,
    "get_study_locations": get_study_locations,
    "get_eligibility_criteria": get_eligibility_criteria,
    "search_by_sponsor": search_by_sponsor,
    "get_trial_statistics": get_trial_statistics,
}


@app.get("/health")
@app.get("/healthz")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


# =============================================================================
# Root SSE endpoint for Azure AI Foundry MCP integration
# =============================================================================

@app.get("/")
async def root_sse(request: Request):
    """
    Root endpoint that serves SSE for MCP communication.
    Azure AI Foundry connects via GET to / for SSE stream.
    """
    global root_message_queue
    root_message_queue = asyncio.Queue()
    
    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(root_message_queue.get(), timeout=30.0)
                    yield f"event: message\ndata: {json.dumps(message)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/")
async def root_post(request: Request):
    """
    Handle JSON-RPC messages posted to root.
    Foundry's MCP client sends requests via POST to the same URL.
    """
    global root_message_queue
    
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        # Process the request (same logic as /mcp endpoint)
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "clinicaltrials-mcp-server", "version": "1.0.0"}
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if tool_name not in TOOL_HANDLERS:
                response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}, "id": request_id}
            else:
                tool_result = await TOOL_HANDLERS[tool_name](arguments)
                result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown method: {method}"}, "id": request_id}
            if root_message_queue:
                await root_message_queue.put(response)
                return JSONResponse(content={"status": "accepted"}, status_code=202)
            return JSONResponse(content=response)
        
        response = {"jsonrpc": "2.0", "result": result, "id": request_id}
        
        if root_message_queue:
            await root_message_queue.put(response)
            return JSONResponse(content={"status": "accepted"}, status_code=202)
        return JSONResponse(content=response)
        
    except Exception as e:
        return JSONResponse(content={"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": None})


# =============================================================================
# /sse endpoint - Standard MCP SSE Transport Protocol for Azure AI Foundry
# =============================================================================

@app.get("/sse")
async def sse_endpoint(request: Request):
    """SSE endpoint implementing MCP SSE transport protocol for Foundry."""
    session_id = str(uuid.uuid4())
    message_queue = asyncio.Queue()
    sse_sessions[session_id] = message_queue
    
    host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
    scheme = request.headers.get("x-forwarded-proto", "https")
    message_endpoint = f"{scheme}://{host}/sse/message/{session_id}"
    
    async def event_generator():
        try:
            yield f"event: endpoint\ndata: {message_endpoint}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(message_queue.get(), timeout=30.0)
                    yield f"event: message\ndata: {json.dumps(message)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            if session_id in sse_sessions:
                del sse_sessions[session_id]
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/sse/message/{session_id}")
async def sse_message_handler(session_id: str, request: Request):
    """Handle JSON-RPC messages for an SSE session."""
    if session_id not in sse_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    message_queue = sse_sessions[session_id]
    
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "clinicaltrials-mcp-server", "version": "1.0.0"}
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if tool_name not in TOOL_HANDLERS:
                response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}, "id": request_id}
                await message_queue.put(response)
                return JSONResponse(content={"status": "accepted"}, status_code=202)
            tool_result = await TOOL_HANDLERS[tool_name](arguments)
            result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown method: {method}"}, "id": request_id}
            await message_queue.put(response)
            return JSONResponse(content={"status": "accepted"}, status_code=202)
        
        response = {"jsonrpc": "2.0", "result": result, "id": request_id}
        await message_queue.put(response)
        return JSONResponse(content={"status": "accepted"}, status_code=202)
        
    except Exception as e:
        return JSONResponse(content={"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": None})


@app.get("/tools")
async def list_tools():
    """List available MCP tools."""
    return {"tools": TOOLS}


@app.post("/tools/call")
async def call_tool(request: Request):
    """Call an MCP tool."""
    try:
        body = await request.json()
        tool_name = body.get("name")
        arguments = body.get("arguments", {})
        
        if tool_name not in TOOL_HANDLERS:
            return JSONResponse(
                status_code=400,
                content={"error": f"Unknown tool: {tool_name}"}
            )
        
        result = await TOOL_HANDLERS[tool_name](arguments)
        return {"result": result}
    
    except httpx.HTTPStatusError as e:
        return JSONResponse(
            status_code=e.response.status_code,
            content={"error": f"ClinicalTrials.gov API error: {str(e)}"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """
    MCP JSON-RPC endpoint for Foundry compatibility.
    Supports initialize, tools/list, and tools/call methods.
    """
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False}
                },
                "serverInfo": {
                    "name": "clinicaltrials-mcp-server",
                    "version": "1.0.0"
                }
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            
            if tool_name not in TOOL_HANDLERS:
                return JSONResponse(content={
                    "jsonrpc": "2.0",
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                    "id": request_id
                })
            
            tool_result = await TOOL_HANDLERS[tool_name](arguments)
            result = {
                "content": [
                    {"type": "text", "text": json.dumps(tool_result, indent=2)}
                ]
            }
        else:
            return JSONResponse(content={
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": f"Unknown method: {method}"},
                "id": request_id
            })
        
        return JSONResponse(content={
            "jsonrpc": "2.0",
            "result": result,
            "id": request_id
        })
    
    except Exception as e:
        return JSONResponse(content={
            "jsonrpc": "2.0",
            "error": {"code": -32603, "message": str(e)},
            "id": body.get("id") if 'body' in dir() else None
        })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
