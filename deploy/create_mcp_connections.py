"""
Create MCP Tool Connections in Azure AI Foundry

This script creates the MCP server connections in Foundry.
Run AFTER containers are deployed and you have the URLs.

Note: Connection creation may require specific permissions or
need to be done in the portal. This script provides the API approach.
"""

import argparse
import json
import os
import sys
from typing import Optional

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient


def create_mcp_connection(
    client: AIProjectClient,
    connection_name: str,
    server_url: str,
    description: Optional[str] = None
) -> dict:
    """Create or update an MCP server connection in Foundry."""
    
    # Note: The connection API may vary - this shows the conceptual approach
    # Actual implementation may need to use REST API directly
    
    print(f"Creating connection: {connection_name} -> {server_url}")
    
    try:
        # Try to get existing connection
        existing = client.connections.get(connection_name)
        print(f"  Connection already exists: {connection_name}")
        return {"status": "exists", "name": connection_name}
    except Exception:
        pass
    
    try:
        # Create new connection
        # Note: This is a placeholder - actual API may differ
        connection = client.connections.create(
            name=connection_name,
            connection_type="MCP",
            target=server_url,
            metadata={
                "description": description or f"MCP server connection for {connection_name}"
            }
        )
        print(f"  Created connection: {connection_name}")
        return {"status": "created", "name": connection_name}
    except AttributeError:
        print(f"  Note: Connection API may not be available via SDK.")
        print(f"  Please create manually in Foundry portal:")
        print(f"    1. Go to Settings -> Connected resources")
        print(f"    2. Add connection: {connection_name}")
        print(f"    3. Type: MCP Server")
        print(f"    4. URL: {server_url}")
        return {"status": "manual_required", "name": connection_name}
    except Exception as e:
        print(f"  Error creating connection: {e}")
        return {"status": "error", "name": connection_name, "error": str(e)}


def main():
    parser = argparse.ArgumentParser(description="Create MCP connections in Foundry")
    parser.add_argument("--config", required=True, help="Path to deployment config JSON")
    parser.add_argument("--urls-file", help="Path to deployed_mcp_urls.json (optional)")
    args = parser.parse_args()
    
    # Load config
    with open(args.config) as f:
        config = json.load(f)
    
    # Load deployed URLs if available
    urls = {}
    urls_file = args.urls_file or os.path.join(os.path.dirname(args.config), "deployed_mcp_urls.json")
    if os.path.exists(urls_file):
        with open(urls_file) as f:
            urls = json.load(f)
        print(f"Loaded MCP URLs from: {urls_file}")
    else:
        # Use config URLs
        for name, server_config in config.get("mcp_servers", {}).items():
            if server_config.get("deployed_url"):
                urls[name] = server_config["deployed_url"]
    
    if not urls:
        print("Error: No MCP server URLs found. Deploy containers first.")
        print(f"Expected file: {urls_file}")
        sys.exit(1)
    
    # Create client
    endpoint = config["foundry_project_endpoint"]
    client = AIProjectClient(
        endpoint=endpoint,
        credential=DefaultAzureCredential()
    )
    print(f"Connected to Foundry project: {config['foundry_project_name']}")
    
    # Connection name mapping
    connection_names = {
        "pubmed": "pubmed-tools",
        "clinicaltrials": "clinicaltrials-tools",
        "openfda": "openfda-tools",
        "uniprot": "uniprot-tools"
    }
    
    results = []
    manual_steps = []
    
    for server_name, url in urls.items():
        connection_name = connection_names.get(server_name, f"{server_name}-tools")
        result = create_mcp_connection(client, connection_name, url)
        results.append(result)
        
        if result["status"] == "manual_required":
            manual_steps.append({
                "name": connection_name,
                "url": url
            })
    
    # Summary
    print("\n" + "="*50)
    print("CONNECTION SUMMARY")
    print("="*50)
    
    created = [r for r in results if r["status"] == "created"]
    existing = [r for r in results if r["status"] == "exists"]
    manual = [r for r in results if r["status"] == "manual_required"]
    errors = [r for r in results if r["status"] == "error"]
    
    print(f"Created: {len(created)}")
    print(f"Already existed: {len(existing)}")
    print(f"Manual steps required: {len(manual)}")
    print(f"Errors: {len(errors)}")
    
    if manual_steps:
        print("\n" + "="*50)
        print("MANUAL STEPS REQUIRED")
        print("="*50)
        print("\nCreate these connections in Foundry portal:")
        print("  1. Go to https://ai.azure.com")
        print("  2. Open your project")
        print("  3. Go to Settings -> Connected resources")
        print("  4. Add each connection:\n")
        
        for step in manual_steps:
            print(f"     Name: {step['name']}")
            print(f"     Type: MCP Server")
            print(f"     URL:  {step['url']}")
            print()


if __name__ == "__main__":
    main()
