"""Get details of the MedAffairs-Orchestrator-agent"""
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

PROJECT_ENDPOINT = "https://ai-nistewart1994ai471214134400.services.ai.azure.com/api/projects/ai-nistewart1994ai47121-project"

client = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=DefaultAzureCredential())

# Get the full agent details using get() instead of list()
try:
    agent = client.agents.get("MedAffairs-Orchestrator-agent")
    print("=== MedAffairs-Orchestrator-agent ===")
    print(f"ID: {agent.id}")
    print(f"Name: {agent.name}")
    
    # Print all attributes
    print("\n=== ALL ATTRIBUTES ===")
    for attr in dir(agent):
        if not attr.startswith('_'):
            try:
                val = getattr(agent, attr)
                if not callable(val):
                    print(f"{attr}: {val}")
            except:
                pass
except Exception as e:
    print(f"Error with get(): {e}")
    print("\nTrying get_version()...")
    try:
        agent = client.agents.get_version("MedAffairs-Orchestrator-agent")
        print("=== Agent Version ===")
        for attr in dir(agent):
            if not attr.startswith('_'):
                try:
                    val = getattr(agent, attr)
                    if not callable(val):
                        print(f"{attr}: {val}")
                except:
                    pass
    except Exception as e2:
        print(f"Error with get_version(): {e2}")
