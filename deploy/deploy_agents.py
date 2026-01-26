"""
Deploy Agents to Azure AI Foundry

This script creates/updates agents in Foundry after MCP servers are deployed.
Use this to set up agents in a new environment.

Usage:
    python deploy_agents.py --config deployment_config.json
    python deploy_agents.py --config deployment_config.json --agent MedAffairs-Orchestrator-agent
"""

import argparse
import json
import os
import sys
from typing import Optional

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition

# Import agent definitions
from agent_definitions import (
    AGENTS_CONFIG,
    PUBMED_AGENT_INSTRUCTIONS,
    CLINICALTRIALS_AGENT_INSTRUCTIONS,
    OPENFDA_AGENT_INSTRUCTIONS,
    UNIPROT_AGENT_INSTRUCTIONS,
    EVIDENCE_GRADER_INSTRUCTIONS,
    COMPLIANCE_CHECKER_INSTRUCTIONS,
    INSIGHT_SYNTHESIZER_INSTRUCTIONS,
    ORCHESTRATOR_INSTRUCTIONS
)


def load_mcp_urls(config_path: str) -> dict:
    """Load deployed MCP server URLs."""
    urls_file = os.path.join(os.path.dirname(config_path), "deployed_mcp_urls.json")
    
    if os.path.exists(urls_file):
        with open(urls_file) as f:
            return json.load(f)
    
    # Fall back to config
    with open(config_path) as f:
        config = json.load(f)
    
    urls = {}
    for name, server in config.get("mcp_servers", {}).items():
        if server.get("deployed_url"):
            urls[name] = server["deployed_url"]
    
    return urls


def create_mcp_tool_definition(
    server_label: str,
    server_url: str,
    connection_id: str = None
) -> dict:
    """Create an MCP tool definition for Foundry.
    
    Args:
        server_label: Label for the MCP server (e.g., "pubmed_tools")
        server_url: URL of the MCP server
        connection_id: Optional - reference to a Foundry connection that stores auth.
                      If None, connects directly to server_url (for unauthenticated servers)
    """
    tool_def = {
        "type": "mcp",
        "server_label": server_label,
        "server_url": server_url,
        "allowed_tools": [],  # Empty = allow all tools
        "require_approval": "never",
    }
    
    # Only include connection_id if provided (needed for authenticated servers)
    if connection_id:
        tool_def["project_connection_id"] = connection_id
    
    return tool_def


def create_mcp_agent(
    client: AIProjectClient,
    name: str,
    instructions: str,
    model: str,
    mcp_server_url: str,
    mcp_connection_id: str,
    server_label: str
) -> dict:
    """Create or update an MCP-enabled agent."""
    
    mcp_tool = create_mcp_tool_definition(
        server_label=server_label,
        server_url=mcp_server_url,
        connection_id=mcp_connection_id
    )
    
    definition = PromptAgentDefinition(
        model=model,
        instructions=instructions,
        tools=[mcp_tool]
    )
    
    try:
        # Try update first
        result = client.agents.update(agent_name=name, definition=definition)
        print(f"  ✅ Updated: {name}")
        return {"status": "updated", "name": name}
    except Exception:
        pass
    
    try:
        # Create new
        result = client.agents.create(name=name, definition=definition)
        print(f"  ✅ Created: {name}")
        return {"status": "created", "name": name}
    except Exception as e:
        print(f"  ❌ Failed: {name} - {e}")
        return {"status": "error", "name": name, "error": str(e)}


def create_prompt_agent(
    client: AIProjectClient,
    name: str,
    instructions: str,
    model: str
) -> dict:
    """Create or update a prompt-only agent (no tools)."""
    
    definition = PromptAgentDefinition(
        model=model,
        instructions=instructions
    )
    
    try:
        result = client.agents.update(agent_name=name, definition=definition)
        print(f"  ✅ Updated: {name}")
        return {"status": "updated", "name": name}
    except Exception:
        pass
    
    try:
        result = client.agents.create(name=name, definition=definition)
        print(f"  ✅ Created: {name}")
        return {"status": "created", "name": name}
    except Exception as e:
        print(f"  ❌ Failed: {name} - {e}")
        return {"status": "error", "name": name, "error": str(e)}


def create_orchestrator_agent(
    client: AIProjectClient,
    name: str,
    instructions: str,
    model: str,
    mcp_urls: dict,
    mcp_connections: list
) -> dict:
    """Create orchestrator agent with all MCP tools."""
    
    # Map connection names to server names
    connection_to_server = {
        "pubmed-tools": "pubmed",
        "clinicaltrials-tools": "clinicaltrials",
        "openfda-tools": "openfda",
        "uniprot-tools": "uniprot"
    }
    
    # Build MCP tools list
    mcp_tools = []
    for connection_id in mcp_connections:
        server_name = connection_to_server.get(connection_id)
        if server_name and server_name in mcp_urls:
            mcp_tools.append(create_mcp_tool_definition(
                server_label=f"{server_name}_tools",
                server_url=mcp_urls[server_name],
                connection_id=connection_id
            ))
    
    if not mcp_tools:
        print(f"  ⚠️  Warning: No MCP tools configured for orchestrator")
    
    definition = PromptAgentDefinition(
        model=model,
        instructions=instructions,
        tools=mcp_tools
    )
    
    try:
        result = client.agents.update(agent_name=name, definition=definition)
        print(f"  ✅ Updated: {name} (with {len(mcp_tools)} MCP tools)")
        return {"status": "updated", "name": name, "tools": len(mcp_tools)}
    except Exception:
        pass
    
    try:
        result = client.agents.create(name=name, definition=definition)
        print(f"  ✅ Created: {name} (with {len(mcp_tools)} MCP tools)")
        return {"status": "created", "name": name, "tools": len(mcp_tools)}
    except Exception as e:
        print(f"  ❌ Failed: {name} - {e}")
        return {"status": "error", "name": name, "error": str(e)}


def deploy_all_agents(config_path: str, specific_agent: Optional[str] = None):
    """Deploy all agents to Foundry."""
    
    # Load config
    with open(config_path) as f:
        config = json.load(f)
    
    # Load MCP URLs
    mcp_urls = load_mcp_urls(config_path)
    print(f"Loaded MCP URLs: {list(mcp_urls.keys())}")
    
    # Create Foundry client
    endpoint = config["foundry_project_endpoint"]
    client = AIProjectClient(
        endpoint=endpoint,
        credential=DefaultAzureCredential()
    )
    print(f"Connected to: {config['foundry_project_name']}")
    
    results = []
    
    # Deploy MCP agents
    if not specific_agent or specific_agent in [a["name"] for a in AGENTS_CONFIG["mcp_agents"]]:
        print("\n📦 Deploying MCP Agents...")
        
        instructions_map = {
            "pubmed": PUBMED_AGENT_INSTRUCTIONS,
            "clinicaltrials": CLINICALTRIALS_AGENT_INSTRUCTIONS,
            "openfda": OPENFDA_AGENT_INSTRUCTIONS,
            "uniprot": UNIPROT_AGENT_INSTRUCTIONS
        }
        
        for agent_config in AGENTS_CONFIG["mcp_agents"]:
            if specific_agent and agent_config["name"] != specific_agent:
                continue
            
            server_name = agent_config["mcp_server"]
            
            if server_name not in mcp_urls:
                print(f"  ⚠️  Skipping {agent_config['name']}: No URL for {server_name}")
                continue
            
            result = create_mcp_agent(
                client=client,
                name=agent_config["name"],
                instructions=instructions_map.get(server_name, agent_config["instructions"]),
                model=agent_config["model"],
                mcp_server_url=mcp_urls[server_name],
                mcp_connection_id=agent_config["mcp_connection"],
                server_label=f"{server_name}_tools"
            )
            results.append(result)
    
    # Deploy prompt agents
    if not specific_agent or specific_agent in [a["name"] for a in AGENTS_CONFIG["prompt_agents"]]:
        print("\n📝 Deploying Prompt Agents...")
        
        instructions_map = {
            "EvidenceGrader-agent": EVIDENCE_GRADER_INSTRUCTIONS,
            "ComplianceChecker-agent": COMPLIANCE_CHECKER_INSTRUCTIONS,
            "InsightSynthesizer-agent": INSIGHT_SYNTHESIZER_INSTRUCTIONS
        }
        
        for agent_config in AGENTS_CONFIG["prompt_agents"]:
            if specific_agent and agent_config["name"] != specific_agent:
                continue
            
            result = create_prompt_agent(
                client=client,
                name=agent_config["name"],
                instructions=instructions_map.get(agent_config["name"], agent_config["instructions"]),
                model=agent_config["model"]
            )
            results.append(result)
    
    # Deploy orchestrator
    orch_config = AGENTS_CONFIG["orchestrator"]
    if not specific_agent or specific_agent == orch_config["name"]:
        print("\n🎯 Deploying Orchestrator Agent...")
        
        result = create_orchestrator_agent(
            client=client,
            name=orch_config["name"],
            instructions=ORCHESTRATOR_INSTRUCTIONS,
            model=orch_config["model"],
            mcp_urls=mcp_urls,
            mcp_connections=orch_config["mcp_connections"]
        )
        results.append(result)
    
    # Summary
    print("\n" + "="*50)
    print("DEPLOYMENT SUMMARY")
    print("="*50)
    
    created = [r for r in results if r.get("status") == "created"]
    updated = [r for r in results if r.get("status") == "updated"]
    errors = [r for r in results if r.get("status") == "error"]
    
    print(f"Created: {len(created)}")
    print(f"Updated: {len(updated)}")
    print(f"Errors:  {len(errors)}")
    
    if errors:
        print("\n❌ Failed Agents:")
        for e in errors:
            print(f"  - {e['name']}: {e.get('error')}")
    
    print("\n📍 Next Steps:")
    print("1. Go to https://ai.azure.com")
    print(f"2. Open project: {config['foundry_project_name']}")
    print("3. Go to Agents section")
    print("4. Test MedAffairs-Orchestrator-agent in Playground")
    
    return results


def main():
    parser = argparse.ArgumentParser(description="Deploy agents to Azure AI Foundry")
    parser.add_argument("--config", required=True, help="Path to deployment config JSON")
    parser.add_argument("--agent", help="Deploy specific agent only")
    args = parser.parse_args()
    
    if not os.path.exists(args.config):
        print(f"Error: Config file not found: {args.config}")
        sys.exit(1)
    
    deploy_all_agents(args.config, args.agent)


if __name__ == "__main__":
    main()
