# Medical Affairs Multi-Agent Workflow

This directory contains a code-based implementation of the Medical Affairs multi-agent workflow using Azure AI Foundry.

## Orchestration Options

This project supports multiple orchestration approaches:

| Approach | File | Description | Copilot Studio |
|----------|------|-------------|----------------|
| **Native Foundry** | `foundry_native_orchestrator.py` | Single orchestrator agent in Foundry that calls specialists via function tools | ✅ Publish directly |
| **Programmatic** | `run_medical_affairs.py` | Python orchestration using OpenAI Responses API | ❌ Client-side only |
| **Agent Framework** | `agent_framework_orchestrator.py` | Local Agent Framework with ConcurrentBuilder | ❌ Client-side only |

### Recommended: Native Foundry Orchestrator

The **Native Foundry Orchestrator** is the recommended approach because it:
- Lives entirely within Foundry (no external hosting needed)
- Can be published to Microsoft 365 Copilot, Teams, or Copilot Studio
- Bypasses the YAML workflow bug (#44596) that affects MCP agents
- Uses function tools to call specialist agents programmatically

```bash
# Create the orchestrator in Foundry
python foundry_native_orchestrator.py --create

# Test with a query
python foundry_native_orchestrator.py --run "What is the efficacy of metformin for type 2 diabetes?"

# Publish to Copilot Studio
python publish_to_copilot_studio.py --m365
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         USER QUERY                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    ORCHESTRATOR (gpt-4o-mini)                               │
│                 Analyzes query, determines routing                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
            ┌───────────────────────┼───────────────────────┐
            │                       │                       │
            ▼                       ▼                       ▼
┌───────────────────┐   ┌───────────────────┐   ┌───────────────────┐
│   PubMed Agent    │   │ ClinicalTrials    │   │   OpenFDA Agent   │
│   (MCP Tools)     │   │   Agent (MCP)     │   │   (MCP Tools)     │
│                   │   │                   │   │                   │
│ • Literature      │   │ • Trial search    │   │ • Adverse events  │
│ • Systematic      │   │ • Phase/status    │   │ • Drug labels     │
│   reviews         │   │ • Endpoints       │   │ • Safety data     │
└───────────────────┘   └───────────────────┘   └───────────────────┘
            │                       │                       │
            │           ┌───────────────────┐               │
            │           │   UniProt Agent   │               │
            │           │   (MCP Tools)     │               │
            │           │                   │               │
            │           │ • Protein targets │               │
            │           │ • Pathways        │               │
            │           │ • MOA data        │               │
            │           └───────────────────┘               │
            │                       │                       │
            └───────────────────────┼───────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    EVIDENCE GRADER (gpt-4o)                                 │
│               Applies GRADE framework to rate evidence                      │
│                   High / Moderate / Low / Very Low                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                  COMPLIANCE CHECKER (gpt-4o)                                │
│                Medical-Legal-Regulatory (MLR) Review                        │
│                APPROVED / CONDITIONAL / REQUIRES_REVIEW                     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                  INSIGHT SYNTHESIZER (gpt-4o)                               │
│              Creates executive summary with citations                       │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         FINAL RESPONSE                                      │
│   • Executive Summary  • Key Findings  • Evidence Quality                   │
│   • Safety Considerations  • Regulatory Status  • Recommendations           │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Files

| File | Description |
|------|-------------|
| `foundry_native_orchestrator.py` | **Recommended** - Native Foundry orchestrator with function tools |
| `publish_to_copilot_studio.py` | Utilities for publishing to Copilot Studio / M365 |
| `medical_affairs_agents.py` | Creates specialist agents in Foundry with MCP tools |
| `run_medical_affairs.py` | Programmatic workflow using OpenAI Responses API |
| `medical_affairs_workflow.yaml` | Declarative workflow definition (has MCP bug) |
| `requirements.txt` | Python dependencies |

## Quick Start

### 1. Install Dependencies

```bash
cd workflows
pip install -r requirements.txt
```

### 2. Create Specialist Agents

```bash
python medical_affairs_agents.py --create
```

### 3. Create Native Orchestrator

```bash
python foundry_native_orchestrator.py --create
```

### 4. Run with a Query

```bash
python foundry_native_orchestrator.py --run "What is the efficacy of metformin?"
```

### 5. Publish to Copilot Studio

```bash
python publish_to_copilot_studio.py --m365
```

## Publishing to Copilot Studio

The native orchestrator can be published to Microsoft 365 Copilot, Teams, or Copilot Studio:

**Option 1: Foundry → M365/Teams (Direct)**
```bash
python publish_to_copilot_studio.py --m365
```

**Option 2: Copilot Studio → Foundry (Connection)**
```bash
python publish_to_copilot_studio.py --studio
```

## MCP Server Endpoints

The workflow connects to these deployed MCP servers:

| Server | URL |
|--------|-----|
| PubMed | `https://pubmed-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp` |
| ClinicalTrials | `https://clinicaltrials-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp` |
| OpenFDA | `https://openfda-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp` |
| UniProt | `https://uniprot-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp` |

## Deploying to Azure AI Foundry

The YAML workflow can be registered with Azure AI Foundry:

```python
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

client = AIProjectClient(
    subscription_id="your-subscription",
    resource_group_name="your-rg",
    project_name="your-project",
    credential=DefaultAzureCredential()
)

# Register workflow
with open("medical_affairs_workflow.yaml") as f:
    workflow_definition = f.read()

client.workflows.create_or_update(
    name="MedicalAffairsWorkflow",
    definition=workflow_definition
)
```

## Customization

### Adding New Data Sources

1. Deploy a new MCP server
2. Add the URL to `MCP_SERVERS` in `agents.py`
3. Create a new agent function (e.g., `create_new_agent()`)
4. Add the agent to the workflow YAML
5. Update the evidence combination step

### Modifying Agent Behavior

Edit the instruction strings in `agents.py`:
- `ORCHESTRATOR_INSTRUCTIONS`
- `PUBMED_AGENT_INSTRUCTIONS`
- `EVIDENCE_GRADER_INSTRUCTIONS`
- etc.

### Changing Models

Update the `model` parameter in the agent creation functions:
- Data agents use `gpt-4o-mini` (cost-effective)
- Analysis agents use `gpt-4o` (more capable)
