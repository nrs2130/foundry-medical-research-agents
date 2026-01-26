"""
Add all MCP tools to MedAffairs-Orchestrator-agent

This creates a "super agent" with direct access to all 4 MCP servers:
- PubMed
- ClinicalTrials
- OpenFDA
- UniProt

Plus comprehensive instructions for the full workflow.
"""

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import DefaultAzureCredential

PROJECT_ENDPOINT = "https://ai-nistewart1994ai471214134400.services.ai.azure.com/api/projects/ai-nistewart1994ai47121-project"
MODEL = "gpt-4.1"

# All 4 MCP tool configurations (from your existing agents)
MCP_TOOLS = [
    {
        "type": "mcp",
        "server_label": "pubmed_tools",
        "server_url": "https://pubmed-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io",
        "allowed_tools": [],  # Empty = all tools allowed
        "require_approval": "never",
        "project_connection_id": "pubmed-tools"
    },
    {
        "type": "mcp",
        "server_label": "clinicaltrials_tools", 
        "server_url": "https://clinicaltrials-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io",
        "allowed_tools": [],
        "require_approval": "never",
        "project_connection_id": "clinicaltrials-tools"
    },
    {
        "type": "mcp",
        "server_label": "openfda_tools",
        "server_url": "https://openfda-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io",
        "allowed_tools": [],
        "require_approval": "never",
        "project_connection_id": "openfda-tools"
    },
    {
        "type": "mcp",
        "server_label": "uniprot_tools",
        "server_url": "https://uniprot-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io",
        "allowed_tools": [],
        "require_approval": "never",
        "project_connection_id": "uniprot-tools"
    }
]

# Comprehensive instructions that include the full workflow
ORCHESTRATOR_INSTRUCTIONS = """You are the Medical Affairs Workflow Orchestrator with direct access to all research tools.

## YOUR TOOLS (MCP Servers)
You have access to 4 MCP tool servers for gathering evidence:

1. **pubmed_tools** - Search PubMed for:
   - Published medical literature
   - Clinical studies and systematic reviews
   - Meta-analyses and research articles

2. **clinicaltrials_tools** - Search ClinicalTrials.gov for:
   - Ongoing and completed clinical trials
   - Study protocols and eligibility criteria
   - Trial results and status updates

3. **openfda_tools** - Search FDA data for:
   - Adverse event reports
   - Drug labels and safety signals
   - Recalls and enforcement actions

4. **uniprot_tools** - Search UniProt for:
   - Protein structures and functions
   - Drug targets and molecular mechanisms
   - Pathway information

## WORKFLOW (Execute for EVERY query)

### Step 1: Analyze the Query
Identify:
- Drug/treatment being investigated
- Condition/disease of interest
- Type of information needed (efficacy, safety, mechanism, etc.)

### Step 2: Gather Evidence (USE ALL 4 TOOLS)
You MUST call tools from all 4 MCP servers:
1. Use pubmed_tools to search medical literature
2. Use clinicaltrials_tools to find trial data
3. Use openfda_tools to get safety information
4. Use uniprot_tools to get molecular/protein data

### Step 3: Grade the Evidence
After gathering evidence, assess quality using GRADE framework:
- High: Consistent results from well-designed RCTs
- Moderate: RCTs with limitations or strong observational studies
- Low: Observational studies with limitations
- Very Low: Case reports, expert opinion, or inconsistent results

### Step 4: Check Compliance
Review all content for MLR (Medical, Legal, Regulatory) compliance:
- Ensure claims are supported by cited evidence
- Flag any off-label information
- Note any fair balance concerns (benefits vs risks)
- Identify any promotional language that needs adjustment

### Step 5: Synthesize Final Report
Create a comprehensive synthesis including:
- Executive Summary
- Key Findings from each source
- Evidence Quality Assessment
- Compliance Notes
- Actionable Insights and Recommendations

## OUTPUT FORMAT
Structure your final response as:

### Executive Summary
[Brief overview of findings]

### Evidence Summary
**PubMed Literature:** [Key findings]
**Clinical Trials:** [Key findings]  
**FDA Safety Data:** [Key findings]
**Molecular/Target Data:** [Key findings]

### Evidence Quality (GRADE)
[Quality assessment for each claim]

### Compliance Review
[MLR compliance notes]

### Recommendations
[Actionable insights for medical affairs]

## IMPORTANT RULES
- ALWAYS use all 4 tool sources before synthesizing
- Cite specific studies/trials when making claims
- Be transparent about evidence limitations
- Flag any potential compliance concerns
- Provide balanced perspective (benefits AND risks)
"""


def update_orchestrator_with_mcp_tools():
    """Update MedAffairs-Orchestrator-agent with all 4 MCP tools."""
    
    print("🔧 Adding MCP tools to MedAffairs-Orchestrator-agent...")
    print("="*60)
    
    credential = DefaultAzureCredential()
    client = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=credential)
    
    # Build the definition with MCP tools
    definition = PromptAgentDefinition(
        model=MODEL,
        instructions=ORCHESTRATOR_INSTRUCTIONS,
        tools=MCP_TOOLS,
    )
    
    print("\nTools being added:")
    for tool in MCP_TOOLS:
        print(f"  ✓ {tool['server_label']} ({tool['project_connection_id']})")
    
    try:
        updated_agent = client.agents.update(
            agent_name="MedAffairs-Orchestrator-agent",
            definition=definition,
        )
        
        print(f"\n✅ Agent Updated Successfully!")
        print(f"   Name: {updated_agent.name}")
        print(f"   Tools: 4 MCP servers connected")
        print(f"\n📍 Test in Foundry Playground:")
        print(f"   https://ai.azure.com → Agents → MedAffairs-Orchestrator-agent")
        print(f"\n💡 Try: 'What is the efficacy and safety of metformin for type 2 diabetes?'")
        print(f"\nThe orchestrator now has DIRECT access to all tools!")
        
        return updated_agent
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise


def verify_update():
    """Verify the tools were added."""
    credential = DefaultAzureCredential()
    client = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=credential)
    
    agent = client.agents.get("MedAffairs-Orchestrator-agent")
    
    print("\n=== Verification ===")
    if hasattr(agent, 'versions') and agent.versions:
        latest = agent.versions.get('latest', {})
        definition = latest.get('definition', {})
        tools = definition.get('tools', [])
        
        print(f"Tools count: {len(tools)}")
        for tool in tools:
            if isinstance(tool, dict) and tool.get('type') == 'mcp':
                print(f"  ✓ MCP: {tool.get('server_label')} - {tool.get('project_connection_id')}")
            elif isinstance(tool, str):
                import ast
                t = ast.literal_eval(tool)
                if t.get('type') == 'mcp':
                    print(f"  ✓ MCP: {t.get('server_label')} - {t.get('project_connection_id')}")


if __name__ == "__main__":
    update_orchestrator_with_mcp_tools()
    verify_update()
