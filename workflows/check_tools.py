"""Check agent tool configurations."""
from medical_affairs_agents import get_client

client = get_client()

agents_to_check = ["PubMed-agent", "ClinicalTrials-Research-agent", "OpenFDA-Drug-Bank-agent", "UniProt-agent"]

for agent in client.agents.list():
    if agent.name in agents_to_check:
        tools = agent.versions.get('latest', {}).get('definition', {}).get('tools', [])
        print(f"\n{agent.name}:")
        for t in tools:
            if hasattr(t, 'type') and t.type == 'mcp':
                print(f"  MCP Tool:")
                print(f"    server_label: {getattr(t, 'server_label', 'N/A')}")
                print(f"    server_url: {getattr(t, 'server_url', 'N/A')}")
                print(f"    allowed_tools: {getattr(t, 'allowed_tools', 'N/A')}")
                print(f"    require_approval: {getattr(t, 'require_approval', 'N/A')}")
                print(f"    project_connection_id: {getattr(t, 'project_connection_id', 'N/A')}")
