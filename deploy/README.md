# Medical Affairs Multi-Agent System - Deployment Guide

This directory contains everything needed to deploy the Medical Affairs Multi-Agent System to a new Azure environment.

## Overview

The system consists of:
- **4 MCP Servers** (Azure Container Apps)
  - PubMed MCP Server
  - ClinicalTrials MCP Server
  - OpenFDA MCP Server
  - UniProt MCP Server

- **8 Foundry Agents**
  - 4 MCP-connected agents (one per MCP server)
  - 3 Prompt agents (Evidence Grader, Compliance Checker, Insight Synthesizer)
  - 1 Orchestrator agent (with all 4 MCP tools)

## Prerequisites

1. **Azure CLI** - [Install](https://aka.ms/installazurecliwindows)
   ```bash
   az login
   az account set --subscription YOUR_SUBSCRIPTION_ID
   ```

2. **Python 3.10+** with packages:
   ```bash
   pip install azure-identity azure-ai-projects
   ```

3. **Docker** (optional - uses ACR build if not available)

4. **Azure AI Foundry Project** - Create at https://ai.azure.com

## Quick Start

### 1. Configure deployment

Edit `deployment_config.json` with your target environment details:

```json
{
    "environment_name": "prod",
    
    // ===== AZURE SUBSCRIPTION (REQUIRED) =====
    "azure_subscription_id": "12345678-1234-1234-1234-123456789abc",
    "azure_resource_group": "rg-medaffairs-prod",
    "azure_location": "eastus",
    
    // ===== CONTAINER INFRASTRUCTURE (optional - auto-created if empty) =====
    "container_apps_environment": "",    // e.g., "cae-prod-medaffairs"
    "container_registry": "",             // e.g., "acrprodmedaffairs"
    
    // ===== FOUNDRY PROJECT (REQUIRED) =====
    "foundry_project_endpoint": "https://your-ai-resource.services.ai.azure.com/api/projects/your-project",
    "foundry_project_name": "your-project-name",
    
    // ===== API KEYS =====
    "mcp_servers": {
        "pubmed": {
            "env_vars": {
                "PUBMED_API_KEY": "your-ncbi-api-key",
                "PUBMED_EMAIL": "your@email.com"
            }
        }
    }
}
```

**Finding Your Foundry Endpoint:**
1. Go to https://ai.azure.com
2. Open your project
3. Go to **Overview** → Copy the **Project endpoint** URL
```

### 2. Run deployment

```bash
cd deploy
python deploy_full_stack.py --config deployment_config.json
```

Or run individual steps:

```bash
# Deploy Azure infrastructure only
python deploy_full_stack.py --config deployment_config.json --step infrastructure

# Build and deploy MCP servers only
python deploy_full_stack.py --config deployment_config.json --step containers

# Create Foundry agents only
python deploy_full_stack.py --config deployment_config.json --step agents
```

### 3. Create MCP Connections in Foundry (Two Options)

**Option A: Create connections in Portal FIRST (Recommended for auth)**

If your MCP servers need authentication (API keys, tokens), create connections first:

1. Go to https://ai.azure.com → Your project → **Settings** → **Connected resources**
2. Add MCP connections with authentication details
3. Run `deploy_agents.py` - it references these connection IDs

**Option B: Direct URL (No auth required)**

If your MCP servers are public/unauthenticated, the script can attach them directly 
using just `server_url` + `server_label` without a connection ID.

After containers are deployed, if using Option A, create MCP connections:

| Connection Name | Type | URL |
|----------------|------|-----|
| pubmed-tools | MCP Server | https://pubmed-mcp-server.YOUR_ENV.eastus.azurecontainerapps.io |
| clinicaltrials-tools | MCP Server | https://clinicaltrials-mcp-server.YOUR_ENV.eastus.azurecontainerapps.io |
| openfda-tools | MCP Server | https://openfda-mcp-server.YOUR_ENV.eastus.azurecontainerapps.io |
| uniprot-tools | MCP Server | https://uniprot-mcp-server.YOUR_ENV.eastus.azurecontainerapps.io |

The actual URLs will be saved to `deployed_mcp_urls.json` after deployment.

### 4. Verify Deployment

1. Go to **Agents** in Foundry
2. Open **MedAffairs-Orchestrator-agent**
3. Verify it shows 4 MCP tools connected
4. Test in Playground: *"What is the efficacy of metformin for type 2 diabetes?"*

## File Structure

```
deploy/
├── README.md                    # This file
├── deployment_config.json       # Configuration (edit this!)
├── deploy_full_stack.py        # Main deployment script
└── deployed_mcp_urls.json      # Generated: MCP server URLs
```

## Configuration Reference

### Multiple Environments

Create separate config files for each environment:

```
deploy/
├── deployment_config_dev.json
├── deployment_config_staging.json
├── deployment_config_prod.json
```

**Example: Development Environment**
```json
{
    "environment_name": "dev",
    "azure_subscription_id": "dev-subscription-id",
    "azure_resource_group": "rg-medaffairs-dev",
    "azure_location": "eastus",
    "foundry_project_endpoint": "https://ai-dev.services.ai.azure.com/api/projects/medaffairs-dev",
    "foundry_project_name": "medaffairs-dev"
}
```

**Example: Production Environment (Different Subscription)**
```json
{
    "environment_name": "prod",
    "azure_subscription_id": "prod-subscription-id",
    "azure_resource_group": "rg-medaffairs-prod",
    "azure_location": "westus2",
    "foundry_project_endpoint": "https://ai-prod.services.ai.azure.com/api/projects/medaffairs-prod",
    "foundry_project_name": "medaffairs-prod"
}
```

Deploy to specific environment:
```bash
python deploy_full_stack.py --config deployment_config_prod.json
```

### deployment_config.json

| Field | Description | Required |
|-------|-------------|----------|
| `environment_name` | Environment identifier (dev, prod, etc.) | Yes |
| `azure_subscription_id` | Your Azure subscription ID | Yes |
| `azure_resource_group` | Resource group name | Yes |
| `azure_location` | Azure region (eastus, westus2, etc.) | Yes |
| `container_apps_environment` | Existing CAE name (or leave empty to create) | No |
| `container_registry` | Existing ACR name (or leave empty to create) | No |
| `foundry_project_endpoint` | Full Foundry project endpoint URL | Yes |
| `foundry_project_name` | Foundry project name | Yes |
| `mcp_servers.*.env_vars` | Environment variables for each server | Varies |

### Environment Variables

**PubMed MCP Server:**
- `PUBMED_API_KEY` - Get from https://www.ncbi.nlm.nih.gov/account/settings/
- `PUBMED_EMAIL` - Your email for NCBI API

**All Servers:**
- `LOG_LEVEL` - Logging level (info, debug, warning)

## Troubleshooting

### "az: command not found"
Install Azure CLI: https://aka.ms/installazurecliwindows

### "Not logged in to Azure"
Run `az login` and select your subscription

### "Container Apps Environment not found"
Ensure the resource group exists and you have permissions

### "Agent already exists"
The script will update existing agents automatically

### "MCP tools not showing in Foundry"
1. Refresh the Foundry page (Ctrl+Shift+R)
2. Check the version dropdown - select latest version
3. Verify MCP connections exist in Settings → Connected resources

## Manual Deployment (Alternative)

If the automated script fails, deploy manually:

### 1. Create Container Registry
```bash
az acr create -g YOUR_RG -n youracr --sku Basic --admin-enabled true
```

### 2. Create Container Apps Environment
```bash
az containerapp env create -n your-cae -g YOUR_RG --location eastus
```

### 3. Build and Deploy Each MCP Server
```bash
# Example for PubMed
cd ../pubmed-mcp
az acr build --registry youracr --image pubmed-mcp-server:latest .
az containerapp create \
  --name pubmed-mcp-server \
  --resource-group YOUR_RG \
  --environment your-cae \
  --image youracr.azurecr.io/pubmed-mcp-server:latest \
  --target-port 8000 \
  --ingress external
```

### 4. Create Agents via Python
```python
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import DefaultAzureCredential

client = AIProjectClient(
    endpoint="YOUR_ENDPOINT",
    credential=DefaultAzureCredential()
)

definition = PromptAgentDefinition(
    model="gpt-4.1",
    instructions="Your agent instructions...",
    tools=[{
        "type": "mcp",
        "server_label": "pubmed_tools",
        "server_url": "https://pubmed-mcp-server.xxx.eastus.azurecontainerapps.io",
        "allowed_tools": [],
        "require_approval": "never",
        "project_connection_id": "pubmed-tools"
    }]
)

client.agents.create(name="PubMed-agent", definition=definition)
```

## Support

For issues with:
- **MCP Servers**: Check Container Apps logs in Azure Portal
- **Foundry Agents**: Check Traces in Foundry Portal
- **Known Bug**: MCP agents in workflows - https://github.com/azure/azure-sdk-for-python/issues/44596
