#!/usr/bin/env python3
"""
Medical Affairs Multi-Agent System - Full Deployment Script

This script automates the complete deployment of:
1. Azure Container Apps Environment (if needed)
2. Azure Container Registry (if needed)
3. 4 MCP Servers (PubMed, ClinicalTrials, OpenFDA, UniProt)
4. 8 Foundry Agents (4 MCP agents, 3 Prompt agents, 1 Orchestrator)

Prerequisites:
- Azure CLI installed and logged in (`az login`)
- Python 3.10+
- Docker installed (for building container images)
- Azure AI Foundry project created

Usage:
    python deploy_full_stack.py --config deployment_config.json
    python deploy_full_stack.py --config deployment_config.json --step infrastructure
    python deploy_full_stack.py --config deployment_config.json --step containers
    python deploy_full_stack.py --config deployment_config.json --step agents
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional

# Check for required packages
try:
    from azure.identity import DefaultAzureCredential
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import PromptAgentDefinition
except ImportError:
    print("Installing required packages...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", 
                          "azure-identity", "azure-ai-projects"])
    from azure.identity import DefaultAzureCredential
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import PromptAgentDefinition


# Orchestrator instructions template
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


class DeploymentManager:
    """Manages the full deployment of the Medical Affairs multi-agent system."""
    
    def __init__(self, config_path: str):
        with open(config_path) as f:
            self.config = json.load(f)
        
        self.subscription_id = self.config["azure_subscription_id"]
        self.resource_group = self.config["azure_resource_group"]
        self.location = self.config["azure_location"]
        self.env_name = self.config["environment_name"]
        
        # Will be populated during deployment
        self.container_apps_env = self.config.get("container_apps_environment", "")
        self.container_registry = self.config.get("container_registry", "")
        self.mcp_server_urls = {}
        
    def run_az_command(self, args: list, capture_output: bool = True) -> str:
        """Run an Azure CLI command."""
        cmd = ["az"] + args
        print(f"  Running: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd, 
            capture_output=capture_output, 
            text=True,
            check=False
        )
        
        if result.returncode != 0:
            print(f"  ⚠️ Warning: {result.stderr}")
        
        return result.stdout.strip() if capture_output else ""
    
    def check_prerequisites(self):
        """Check that all prerequisites are met."""
        print("\n🔍 Checking prerequisites...")
        
        # Check Azure CLI
        try:
            result = subprocess.run(["az", "version"], capture_output=True, text=True)
            if result.returncode != 0:
                raise Exception("Azure CLI not installed")
            print("  ✓ Azure CLI installed")
        except FileNotFoundError:
            print("  ❌ Azure CLI not found. Install from: https://aka.ms/installazurecliwindows")
            sys.exit(1)
        
        # Check logged in
        result = subprocess.run(["az", "account", "show"], capture_output=True, text=True)
        if result.returncode != 0:
            print("  ❌ Not logged in to Azure. Run: az login")
            sys.exit(1)
        print("  ✓ Logged in to Azure")
        
        # Check Docker
        try:
            result = subprocess.run(["docker", "version"], capture_output=True, text=True)
            if result.returncode != 0:
                raise Exception("Docker not running")
            print("  ✓ Docker installed and running")
        except FileNotFoundError:
            print("  ⚠️ Docker not found - will use Azure Container Registry build")
        
        # Check config
        if not self.subscription_id:
            print("  ❌ azure_subscription_id not set in config")
            sys.exit(1)
        if not self.resource_group:
            print("  ❌ azure_resource_group not set in config")
            sys.exit(1)
        if not self.config.get("foundry_project_endpoint"):
            print("  ❌ foundry_project_endpoint not set in config")
            sys.exit(1)
        
        print("  ✓ Configuration valid")
        
    def deploy_infrastructure(self):
        """Deploy Azure infrastructure (Container Apps Environment, Registry)."""
        print("\n🏗️ Deploying Azure Infrastructure...")
        
        # Set subscription
        self.run_az_command(["account", "set", "--subscription", self.subscription_id])
        
        # Create resource group if needed
        print("\n  Creating resource group...")
        self.run_az_command([
            "group", "create",
            "--name", self.resource_group,
            "--location", self.location
        ])
        
        # Create Container Registry if not specified
        if not self.container_registry:
            self.container_registry = f"acr{self.env_name}medaffairs"
            print(f"\n  Creating Container Registry: {self.container_registry}...")
            self.run_az_command([
                "acr", "create",
                "--resource-group", self.resource_group,
                "--name", self.container_registry,
                "--sku", "Basic",
                "--admin-enabled", "true"
            ])
        
        # Create Container Apps Environment if not specified
        if not self.container_apps_env:
            self.container_apps_env = f"cae-{self.env_name}-medaffairs"
            print(f"\n  Creating Container Apps Environment: {self.container_apps_env}...")
            self.run_az_command([
                "containerapp", "env", "create",
                "--name", self.container_apps_env,
                "--resource-group", self.resource_group,
                "--location", self.location
            ])
        
        print("\n  ✅ Infrastructure deployed!")
        print(f"     Container Registry: {self.container_registry}")
        print(f"     Container Apps Env: {self.container_apps_env}")
        
    def build_and_deploy_mcp_servers(self):
        """Build and deploy all MCP servers to Container Apps."""
        print("\n🐳 Building and Deploying MCP Servers...")
        
        # Get ACR credentials
        acr_server = f"{self.container_registry}.azurecr.io"
        
        # Enable admin access
        self.run_az_command([
            "acr", "update",
            "--name", self.container_registry,
            "--admin-enabled", "true"
        ])
        
        for server_key, server_config in self.config["mcp_servers"].items():
            server_name = server_config["name"]
            source_dir = server_config["source_dir"]
            
            print(f"\n  📦 Deploying {server_name}...")
            
            # Build image using ACR
            image_name = f"{acr_server}/{server_name}:latest"
            
            print(f"    Building image: {image_name}")
            self.run_az_command([
                "acr", "build",
                "--registry", self.container_registry,
                "--image", f"{server_name}:latest",
                "--file", f"../{source_dir}/Dockerfile",
                f"../{source_dir}"
            ])
            
            # Prepare environment variables
            env_vars = []
            for key, value in server_config.get("env_vars", {}).items():
                if value:  # Only add if value is set
                    env_vars.extend(["--env-vars", f"{key}={value}"])
            
            # Deploy to Container Apps
            print(f"    Deploying to Container Apps...")
            result = self.run_az_command([
                "containerapp", "create",
                "--name", server_name,
                "--resource-group", self.resource_group,
                "--environment", self.container_apps_env,
                "--image", image_name,
                "--target-port", str(server_config["port"]),
                "--ingress", "external",
                "--registry-server", acr_server,
                "--query", "properties.configuration.ingress.fqdn",
                "--output", "tsv"
            ] + env_vars)
            
            # Get the URL
            fqdn = result.strip()
            if fqdn:
                server_url = f"https://{fqdn}"
            else:
                # Query for the URL
                fqdn = self.run_az_command([
                    "containerapp", "show",
                    "--name", server_name,
                    "--resource-group", self.resource_group,
                    "--query", "properties.configuration.ingress.fqdn",
                    "--output", "tsv"
                ]).strip()
                server_url = f"https://{fqdn}"
            
            self.mcp_server_urls[server_key] = server_url
            print(f"    ✅ {server_name}: {server_url}")
        
        print("\n  ✅ All MCP servers deployed!")
        
    def create_foundry_connections(self):
        """Create MCP tool connections in Foundry project."""
        print("\n🔗 Creating Foundry MCP Connections...")
        
        # This typically needs to be done via REST API or Foundry UI
        # The SDK doesn't directly support creating connections
        
        print("  ⚠️ MCP connections must be created in Foundry portal:")
        print(f"     Go to: https://ai.azure.com")
        print(f"     Project: {self.config['foundry_project_name']}")
        print(f"     Settings > Connected resources > + Connection")
        print()
        
        for server_key, server_config in self.config["mcp_servers"].items():
            connection_name = server_config["connection_name"]
            server_url = self.mcp_server_urls.get(server_key, "URL_NOT_YET_DEPLOYED")
            print(f"     Connection: {connection_name}")
            print(f"     URL: {server_url}")
            print()
        
        # Save URLs to file for reference
        urls_file = Path("deployed_mcp_urls.json")
        with open(urls_file, "w") as f:
            json.dump(self.mcp_server_urls, f, indent=2)
        print(f"  📄 URLs saved to: {urls_file}")
        
    def create_agents(self):
        """Create all agents in Foundry."""
        print("\n🤖 Creating Foundry Agents...")
        
        credential = DefaultAzureCredential()
        client = AIProjectClient(
            endpoint=self.config["foundry_project_endpoint"],
            credential=credential
        )
        
        # Create MCP agents (with tools)
        for agent_key, agent_config in self.config["agents"].items():
            agent_name = agent_config["name"]
            model = agent_config["model"]
            instructions = agent_config["instructions"]
            
            # Replace placeholder for orchestrator
            if instructions == "ORCHESTRATOR_INSTRUCTIONS":
                instructions = ORCHESTRATOR_INSTRUCTIONS
            
            print(f"\n  Creating {agent_name}...")
            
            # Build tools list
            tools = []
            
            # Single MCP connection
            if agent_config.get("mcp_connection"):
                connection_name = agent_config["mcp_connection"]
                server_key = connection_name.replace("-tools", "")
                server_url = self.mcp_server_urls.get(server_key, "")
                
                if server_url:
                    tools.append({
                        "type": "mcp",
                        "server_label": f"{server_key}_tools",
                        "server_url": server_url,
                        "allowed_tools": [],
                        "require_approval": "never",
                        "project_connection_id": connection_name
                    })
            
            # Multiple MCP connections (orchestrator)
            if agent_config.get("mcp_connections"):
                for connection_name in agent_config["mcp_connections"]:
                    server_key = connection_name.replace("-tools", "")
                    server_url = self.mcp_server_urls.get(server_key, "")
                    
                    if server_url:
                        tools.append({
                            "type": "mcp",
                            "server_label": f"{server_key}_tools",
                            "server_url": server_url,
                            "allowed_tools": [],
                            "require_approval": "never",
                            "project_connection_id": connection_name
                        })
            
            # Create agent definition
            definition = PromptAgentDefinition(
                model=model,
                instructions=instructions,
                tools=tools if tools else None,
            )
            
            try:
                # Try to create new agent
                agent = client.agents.create(
                    name=agent_name,
                    definition=definition,
                )
                print(f"    ✅ Created: {agent_name}")
            except Exception as e:
                if "already exists" in str(e).lower():
                    # Update existing agent
                    try:
                        agent = client.agents.update(
                            agent_name=agent_name,
                            definition=definition,
                        )
                        print(f"    ✅ Updated: {agent_name}")
                    except Exception as e2:
                        print(f"    ⚠️ Could not update {agent_name}: {e2}")
                else:
                    print(f"    ⚠️ Error creating {agent_name}: {e}")
        
        print("\n  ✅ All agents created!")
        
    def deploy_all(self):
        """Run full deployment."""
        print("=" * 60)
        print("🚀 Medical Affairs Multi-Agent System Deployment")
        print("=" * 60)
        
        self.check_prerequisites()
        self.deploy_infrastructure()
        self.build_and_deploy_mcp_servers()
        self.create_foundry_connections()
        self.create_agents()
        
        print("\n" + "=" * 60)
        print("✅ DEPLOYMENT COMPLETE!")
        print("=" * 60)
        print("\n📍 Next Steps:")
        print("1. Create MCP connections in Foundry portal (see URLs above)")
        print("2. Test agents in Foundry Playground")
        print("3. Verify MedAffairs-Orchestrator-agent has all 4 MCP tools")
        print(f"\n🌐 Foundry Portal: https://ai.azure.com")


def main():
    parser = argparse.ArgumentParser(
        description="Deploy Medical Affairs Multi-Agent System to Azure"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="deployment_config.json",
        help="Path to deployment configuration file"
    )
    parser.add_argument(
        "--step",
        type=str,
        choices=["all", "infrastructure", "containers", "connections", "agents"],
        default="all",
        help="Deployment step to run"
    )
    
    args = parser.parse_args()
    
    # Change to deploy directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    manager = DeploymentManager(args.config)
    
    if args.step == "all":
        manager.deploy_all()
    elif args.step == "infrastructure":
        manager.check_prerequisites()
        manager.deploy_infrastructure()
    elif args.step == "containers":
        manager.check_prerequisites()
        manager.build_and_deploy_mcp_servers()
    elif args.step == "connections":
        manager.create_foundry_connections()
    elif args.step == "agents":
        manager.create_agents()


if __name__ == "__main__":
    main()
