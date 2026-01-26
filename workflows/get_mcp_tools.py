"""
Get MCP tool configurations from existing agents and add them to orchestrator
"""

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
import json

PROJECT_ENDPOINT = "https://ai-nistewart1994ai471214134400.services.ai.azure.com/api/projects/ai-nistewart1994ai47121-project"

def get_agent_tools(agent_name):
    """Get tools configuration from an agent."""
    credential = DefaultAzureCredential()
    client = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=credential)
    
    agent = client.agents.get(agent_name)
    
    print(f"\n=== {agent_name} ===")
    
    if hasattr(agent, 'versions') and agent.versions:
        latest = agent.versions.get('latest', {})
        definition = latest.get('definition', {})
        tools = definition.get('tools', [])
        
        print(f"Tools count: {len(tools)}")
        for i, tool in enumerate(tools):
            print(f"\nTool {i+1}:")
            print(json.dumps(tool, indent=2, default=str))
        
        return tools
    return []


def main():
    # Get tools from each MCP agent
    mcp_agents = [
        "PubMed-agent",
        "ClinicalTrials-Research-agent", 
        "OpenFDA-Drug-Bank-agent",
        "UniProt-agent"
    ]
    
    all_tools = {}
    for agent_name in mcp_agents:
        try:
            tools = get_agent_tools(agent_name)
            all_tools[agent_name] = tools
        except Exception as e:
            print(f"Error getting {agent_name}: {e}")
    
    return all_tools


if __name__ == "__main__":
    main()
