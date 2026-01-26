"""
UniProt MCP HTTP Server for Azure AI Foundry

This server provides an HTTP wrapper around the UniProt REST API
for use with AI Foundry's MCP tool integration.

Provides access to protein data including sequences, domains,
variants, and proteomics information.
"""
import os
import json
import asyncio
import uuid
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn
from typing import Optional, List

app = FastAPI(title="UniProt MCP Server")

# Global message queue for root SSE
root_message_queue = None

# SSE session storage for MCP connections
sse_sessions = {}

# UniProt API base URL
UNIPROT_API_BASE = "https://rest.uniprot.org"

# Tool definitions for MCP
TOOLS = [
    {
        "name": "get_protein_by_accession",
        "description": "Retrieve detailed information about a protein by its UniProt accession number. Returns protein name, gene, organism, function, sequence length, and more.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number (e.g., P01308 for human insulin, P38398 for BRCA1)"
                }
            },
            "required": ["accession"]
        }
    },
    {
        "name": "search_proteins",
        "description": "Search UniProt for proteins matching a query. Can search by gene name, protein name, organism, function, or keywords.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query (e.g., 'insulin human', 'BRCA1', 'kinase AND organism:human')"
                },
                "organism": {
                    "type": "string",
                    "description": "Filter by organism (e.g., 'human', 'mouse', 'Homo sapiens')"
                },
                "gene": {
                    "type": "string",
                    "description": "Filter by gene name"
                },
                "reviewed": {
                    "type": "boolean",
                    "description": "Only return reviewed (Swiss-Prot) entries",
                    "default": True
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (default 10, max 100)",
                    "default": 10
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "get_protein_sequence",
        "description": "Retrieve the amino acid sequence for a protein in FASTA format.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number (e.g., P01308)"
                }
            },
            "required": ["accession"]
        }
    },
    {
        "name": "get_protein_features",
        "description": "Retrieve protein features including domains, active sites, binding sites, variants, and post-translational modifications.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number (e.g., P38398 for BRCA1)"
                },
                "feature_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Filter by feature types: 'domain', 'binding', 'active_site', 'variant', 'modification', 'region'. Leave empty for all features."
                }
            },
            "required": ["accession"]
        }
    },
    {
        "name": "get_protein_interactions",
        "description": "Get protein-protein interactions for a given protein.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number"
                }
            },
            "required": ["accession"]
        }
    },
    {
        "name": "get_protein_structure",
        "description": "Get 3D structure information and links to PDB entries for a protein.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number"
                }
            },
            "required": ["accession"]
        }
    },
    {
        "name": "search_by_sequence",
        "description": "Search UniProt by amino acid sequence using BLAST to find similar proteins.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "Amino acid sequence to search (single letter code)"
                },
                "threshold": {
                    "type": "number",
                    "description": "E-value threshold (default 10)",
                    "default": 10
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results",
                    "default": 10
                }
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "get_protein_go_terms",
        "description": "Get Gene Ontology (GO) annotations for a protein including molecular function, biological process, and cellular component.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accession": {
                    "type": "string",
                    "description": "UniProt accession number"
                }
            },
            "required": ["accession"]
        }
    }
]


async def get_protein_by_accession(args: dict) -> dict:
    """Get detailed protein information by accession."""
    accession = args["accession"].upper().strip()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.json",
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    # Extract key information
    protein_name = data.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value", "Unknown")
    
    # Get gene names
    genes = data.get("genes", [])
    gene_names = [g.get("geneName", {}).get("value") for g in genes if g.get("geneName")]
    
    # Get organism
    organism = data.get("organism", {}).get("scientificName", "Unknown")
    
    # Get function from comments
    function = None
    for comment in data.get("comments", []):
        if comment.get("commentType") == "FUNCTION":
            texts = comment.get("texts", [])
            if texts:
                function = texts[0].get("value")
                break
    
    # Get sequence info
    sequence_info = data.get("sequence", {})
    
    return {
        "accession": data.get("primaryAccession"),
        "entryType": data.get("entryType"),
        "proteinName": protein_name,
        "geneNames": gene_names,
        "organism": organism,
        "organismTaxId": data.get("organism", {}).get("taxonId"),
        "function": function,
        "sequenceLength": sequence_info.get("length"),
        "sequenceMass": sequence_info.get("molWeight"),
        "lastModified": data.get("entryAudit", {}).get("lastAnnotationUpdateDate"),
        "keywords": [kw.get("name") for kw in data.get("keywords", [])[:10]]
    }


async def search_proteins(args: dict) -> dict:
    """Search UniProt for proteins."""
    query_parts = [args["query"]]
    
    if args.get("organism"):
        query_parts.append(f"organism_name:{args['organism']}")
    
    if args.get("gene"):
        query_parts.append(f"gene:{args['gene']}")
    
    if args.get("reviewed", True):
        query_parts.append("reviewed:true")
    
    query = " AND ".join(query_parts)
    limit = min(args.get("limit", 10), 100)
    
    params = {
        "query": query,
        "format": "json",
        "size": limit,
        "fields": "accession,protein_name,gene_names,organism_name,length,reviewed"
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/search",
            params=params,
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    results = []
    for entry in data.get("results", []):
        protein_name = entry.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value")
        if not protein_name:
            protein_name = entry.get("proteinDescription", {}).get("submissionNames", [{}])[0].get("fullName", {}).get("value", "Unknown")
        
        genes = entry.get("genes", [])
        gene_name = genes[0].get("geneName", {}).get("value") if genes else None
        
        results.append({
            "accession": entry.get("primaryAccession"),
            "proteinName": protein_name,
            "geneName": gene_name,
            "organism": entry.get("organism", {}).get("scientificName"),
            "length": entry.get("sequence", {}).get("length"),
            "reviewed": entry.get("entryType") == "UniProtKB reviewed (Swiss-Prot)"
        })
    
    return {
        "query": query,
        "totalResults": len(results),
        "proteins": results
    }


async def get_protein_sequence(args: dict) -> dict:
    """Get protein sequence in FASTA format."""
    accession = args["accession"].upper().strip()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.fasta",
            timeout=30.0
        )
        response.raise_for_status()
        fasta = response.text
    
    # Parse FASTA
    lines = fasta.strip().split("\n")
    header = lines[0] if lines else ""
    sequence = "".join(lines[1:]) if len(lines) > 1 else ""
    
    return {
        "accession": accession,
        "header": header,
        "sequence": sequence,
        "length": len(sequence),
        "fasta": fasta
    }


async def get_protein_features(args: dict) -> dict:
    """Get protein features (domains, variants, PTMs, etc.)."""
    accession = args["accession"].upper().strip()
    feature_types = args.get("feature_types", [])
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.json",
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    features = data.get("features", [])
    
    # Filter by type if specified
    type_mapping = {
        "domain": ["Domain", "Repeat"],
        "binding": ["Binding site", "Active site", "Metal binding"],
        "active_site": ["Active site"],
        "variant": ["Natural variant", "Mutagenesis"],
        "modification": ["Modified residue", "Glycosylation", "Disulfide bond", "Cross-link"],
        "region": ["Region", "Motif", "Compositional bias"]
    }
    
    if feature_types:
        allowed_types = set()
        for ft in feature_types:
            allowed_types.update(type_mapping.get(ft.lower(), [ft]))
        features = [f for f in features if f.get("type") in allowed_types]
    
    formatted_features = []
    for f in features[:50]:  # Limit to 50 features
        location = f.get("location", {})
        start = location.get("start", {}).get("value")
        end = location.get("end", {}).get("value")
        
        formatted_features.append({
            "type": f.get("type"),
            "description": f.get("description"),
            "start": start,
            "end": end,
            "evidences": len(f.get("evidences", []))
        })
    
    return {
        "accession": accession,
        "totalFeatures": len(data.get("features", [])),
        "featuresShown": len(formatted_features),
        "features": formatted_features
    }


async def get_protein_interactions(args: dict) -> dict:
    """Get protein-protein interactions."""
    accession = args["accession"].upper().strip()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.json",
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    interactions = []
    for comment in data.get("comments", []):
        if comment.get("commentType") == "INTERACTION":
            for interaction in comment.get("interactions", []):
                interactant = interaction.get("interactantTwo", {})
                interactions.append({
                    "interactant": interactant.get("uniProtkbAccession"),
                    "geneName": interactant.get("geneName"),
                    "intActId": interactant.get("intActId"),
                    "numberOfExperiments": interaction.get("numberOfExperiments")
                })
    
    return {
        "accession": accession,
        "totalInteractions": len(interactions),
        "interactions": interactions[:20]  # Limit to 20
    }


async def get_protein_structure(args: dict) -> dict:
    """Get 3D structure information."""
    accession = args["accession"].upper().strip()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.json",
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    # Get PDB cross-references
    pdb_refs = []
    for xref in data.get("uniProtKBCrossReferences", []):
        if xref.get("database") == "PDB":
            properties = {p.get("key"): p.get("value") for p in xref.get("properties", [])}
            pdb_refs.append({
                "pdbId": xref.get("id"),
                "method": properties.get("Method"),
                "resolution": properties.get("Resolution"),
                "chains": properties.get("Chains")
            })
    
    # Get AlphaFold reference
    alphafold = None
    for xref in data.get("uniProtKBCrossReferences", []):
        if xref.get("database") == "AlphaFoldDB":
            alphafold = {
                "id": xref.get("id"),
                "url": f"https://alphafold.ebi.ac.uk/entry/{xref.get('id')}"
            }
            break
    
    return {
        "accession": accession,
        "pdbStructures": pdb_refs[:10],
        "totalPdbStructures": len(pdb_refs),
        "alphafold": alphafold
    }


async def search_by_sequence(args: dict) -> dict:
    """Search by sequence similarity (BLAST)."""
    # Note: UniProt BLAST requires job submission - simplified version using ID mapping
    sequence = args["sequence"].upper().replace(" ", "").replace("\n", "")
    
    # For a simple implementation, we'll search for exact or partial matches
    # Full BLAST would require async job handling
    
    return {
        "message": "Sequence similarity search requires BLAST job submission. For quick lookups, use search_proteins with keywords or get_protein_by_accession if you know the ID.",
        "sequenceLength": len(sequence),
        "suggestion": "Try searching UniProt BLAST directly at https://www.uniprot.org/blast"
    }


async def get_protein_go_terms(args: dict) -> dict:
    """Get Gene Ontology annotations."""
    accession = args["accession"].upper().strip()
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{UNIPROT_API_BASE}/uniprotkb/{accession}.json",
            timeout=30.0
        )
        response.raise_for_status()
        data = response.json()
    
    go_terms = {
        "molecularFunction": [],
        "biologicalProcess": [],
        "cellularComponent": []
    }
    
    for xref in data.get("uniProtKBCrossReferences", []):
        if xref.get("database") == "GO":
            go_id = xref.get("id")
            properties = {p.get("key"): p.get("value") for p in xref.get("properties", [])}
            term = properties.get("GoTerm", "")
            
            entry = {
                "goId": go_id,
                "term": term.split(":")[-1] if ":" in term else term,
                "evidence": properties.get("GoEvidenceType")
            }
            
            if term.startswith("F:"):
                go_terms["molecularFunction"].append(entry)
            elif term.startswith("P:"):
                go_terms["biologicalProcess"].append(entry)
            elif term.startswith("C:"):
                go_terms["cellularComponent"].append(entry)
    
    return {
        "accession": accession,
        "goTerms": go_terms,
        "totalTerms": sum(len(v) for v in go_terms.values())
    }


# Tool dispatcher
TOOL_HANDLERS = {
    "get_protein_by_accession": get_protein_by_accession,
    "search_proteins": search_proteins,
    "get_protein_sequence": get_protein_sequence,
    "get_protein_features": get_protein_features,
    "get_protein_interactions": get_protein_interactions,
    "get_protein_structure": get_protein_structure,
    "search_by_sequence": search_by_sequence,
    "get_protein_go_terms": get_protein_go_terms,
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
    """Root endpoint that serves SSE for MCP communication."""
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
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/")
async def root_post(request: Request):
    """Handle JSON-RPC messages posted to root."""
    global root_message_queue
    
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "uniprot-mcp-server", "version": "1.0.0"}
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
                "serverInfo": {"name": "uniprot-mcp-server", "version": "1.0.0"}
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
            content={"error": f"UniProt API error: {str(e)}"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """MCP JSON-RPC endpoint for Foundry compatibility."""
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "uniprot-mcp-server", "version": "1.0.0"}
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
            result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            return JSONResponse(content={
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": f"Unknown method: {method}"},
                "id": request_id
            })
        
        return JSONResponse(content={"jsonrpc": "2.0", "result": result, "id": request_id})
    
    except Exception as e:
        return JSONResponse(content={
            "jsonrpc": "2.0",
            "error": {"code": -32603, "message": str(e)},
            "id": body.get("id") if 'body' in dir() else None
        })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
