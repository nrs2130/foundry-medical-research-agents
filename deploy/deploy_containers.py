"""
Deploy MCP Servers to Azure Container Apps

This script builds and deploys the MCP server containers.
Run this before deploy_agents.py.

Usage:
    python deploy_containers.py --config deployment_config.json
    python deploy_containers.py --config deployment_config.json --server pubmed
"""

import argparse
import json
import os
import subprocess
import sys
from typing import Optional


def run_az_command(command: str, capture_output: bool = True) -> tuple:
    """Run an Azure CLI command."""
    full_command = f"az {command}"
    print(f"  Running: {full_command[:80]}...")
    
    result = subprocess.run(
        full_command,
        shell=True,
        capture_output=capture_output,
        text=True
    )
    
    return result.returncode, result.stdout, result.stderr


def ensure_resource_group(resource_group: str, location: str) -> bool:
    """Ensure resource group exists."""
    code, stdout, stderr = run_az_command(
        f'group show --name {resource_group}'
    )
    
    if code == 0:
        print(f"  ✅ Resource group exists: {resource_group}")
        return True
    
    print(f"  Creating resource group: {resource_group}")
    code, stdout, stderr = run_az_command(
        f'group create --name {resource_group} --location {location}'
    )
    
    if code == 0:
        print(f"  ✅ Created resource group: {resource_group}")
        return True
    
    print(f"  ❌ Failed to create resource group: {stderr}")
    return False


def ensure_container_registry(registry_name: str, resource_group: str) -> bool:
    """Ensure container registry exists."""
    code, stdout, stderr = run_az_command(
        f'acr show --name {registry_name}'
    )
    
    if code == 0:
        print(f"  ✅ Container registry exists: {registry_name}")
        return True
    
    print(f"  Creating container registry: {registry_name}")
    code, stdout, stderr = run_az_command(
        f'acr create --resource-group {resource_group} --name {registry_name} --sku Basic --admin-enabled true'
    )
    
    if code == 0:
        print(f"  ✅ Created container registry: {registry_name}")
        return True
    
    print(f"  ❌ Failed to create registry: {stderr}")
    return False


def ensure_container_apps_environment(env_name: str, resource_group: str, location: str) -> str:
    """Ensure Container Apps Environment exists, return the domain suffix."""
    code, stdout, stderr = run_az_command(
        f'containerapp env show --name {env_name} --resource-group {resource_group}'
    )
    
    if code == 0:
        env_data = json.loads(stdout)
        domain = env_data.get("properties", {}).get("defaultDomain", "")
        print(f"  ✅ Container Apps Environment exists: {env_name}")
        print(f"     Domain: {domain}")
        return domain
    
    print(f"  Creating Container Apps Environment: {env_name}")
    code, stdout, stderr = run_az_command(
        f'containerapp env create --name {env_name} --resource-group {resource_group} --location {location}'
    )
    
    if code != 0:
        print(f"  ❌ Failed to create environment: {stderr}")
        return ""
    
    # Get the domain
    code, stdout, stderr = run_az_command(
        f'containerapp env show --name {env_name} --resource-group {resource_group}'
    )
    
    if code == 0:
        env_data = json.loads(stdout)
        domain = env_data.get("properties", {}).get("defaultDomain", "")
        print(f"  ✅ Created Container Apps Environment")
        print(f"     Domain: {domain}")
        return domain
    
    return ""


def build_and_deploy_container(
    server_name: str,
    source_path: str,
    registry_name: str,
    resource_group: str,
    env_name: str,
    env_vars: dict
) -> str:
    """Build and deploy a single MCP server container."""
    
    image_name = f"{server_name}-mcp-server"
    container_name = f"{server_name}-mcp-server"
    
    print(f"\n  Building {image_name}...")
    
    # Build using ACR
    code, stdout, stderr = run_az_command(
        f'acr build --registry {registry_name} --image {image_name}:latest {source_path}'
    )
    
    if code != 0:
        print(f"  ❌ Build failed: {stderr}")
        return ""
    
    print(f"  ✅ Built image: {image_name}")
    
    # Get registry login server
    code, stdout, stderr = run_az_command(
        f'acr show --name {registry_name} --query loginServer -o tsv'
    )
    login_server = stdout.strip()
    full_image = f"{login_server}/{image_name}:latest"
    
    # Build env vars string
    env_string = ""
    for key, value in env_vars.items():
        env_string += f' --env-vars {key}="{value}"'
    
    # Deploy container app
    print(f"  Deploying {container_name}...")
    
    # Check if exists
    code, stdout, stderr = run_az_command(
        f'containerapp show --name {container_name} --resource-group {resource_group}'
    )
    
    if code == 0:
        # Update existing
        code, stdout, stderr = run_az_command(
            f'containerapp update --name {container_name} --resource-group {resource_group} '
            f'--image {full_image}{env_string}'
        )
    else:
        # Create new
        code, stdout, stderr = run_az_command(
            f'containerapp create --name {container_name} --resource-group {resource_group} '
            f'--environment {env_name} --image {full_image} '
            f'--target-port 8000 --ingress external '
            f'--registry-server {login_server}{env_string}'
        )
    
    if code != 0:
        print(f"  ❌ Deploy failed: {stderr}")
        return ""
    
    # Get the FQDN
    code, stdout, stderr = run_az_command(
        f'containerapp show --name {container_name} --resource-group {resource_group} '
        f'--query "properties.configuration.ingress.fqdn" -o tsv'
    )
    
    fqdn = stdout.strip()
    url = f"https://{fqdn}" if fqdn else ""
    
    print(f"  ✅ Deployed: {url}")
    return url


def deploy_all_containers(config_path: str, specific_server: Optional[str] = None):
    """Deploy all MCP server containers."""
    
    with open(config_path) as f:
        config = json.load(f)
    
    resource_group = config["azure_resource_group"]
    location = config["azure_location"]
    registry_name = config.get("container_registry", f"acr{config['environment_name']}medaffairs")
    env_name = config.get("container_apps_environment", f"cae-{config['environment_name']}-medaffairs")
    
    # Get workspace root (parent of deploy folder)
    workspace_root = os.path.dirname(os.path.dirname(config_path))
    
    print("="*50)
    print("MCP SERVER DEPLOYMENT")
    print("="*50)
    print(f"Resource Group: {resource_group}")
    print(f"Location: {location}")
    print(f"Registry: {registry_name}")
    print(f"Environment: {env_name}")
    
    # Ensure infrastructure exists
    print("\n📦 Setting up infrastructure...")
    
    if not ensure_resource_group(resource_group, location):
        sys.exit(1)
    
    if not ensure_container_registry(registry_name, resource_group):
        sys.exit(1)
    
    domain = ensure_container_apps_environment(env_name, resource_group, location)
    if not domain:
        sys.exit(1)
    
    # Map server names to source directories
    server_dirs = {
        "pubmed": "pubmed-mcp",
        "clinicaltrials": "clinicaltrials-mcp",
        "openfda": "openfda-mcp",
        "uniprot": "uniprot-mcp"
    }
    
    deployed_urls = {}
    
    print("\n🐳 Building and deploying containers...")
    
    for server_name, server_config in config.get("mcp_servers", {}).items():
        if specific_server and server_name != specific_server:
            continue
        
        source_dir = server_dirs.get(server_name)
        if not source_dir:
            print(f"  ⚠️  Unknown server: {server_name}")
            continue
        
        source_path = os.path.join(workspace_root, source_dir)
        if not os.path.exists(source_path):
            print(f"  ⚠️  Source not found: {source_path}")
            continue
        
        print(f"\n📤 Deploying {server_name}...")
        
        env_vars = server_config.get("env_vars", {})
        url = build_and_deploy_container(
            server_name=server_name,
            source_path=source_path,
            registry_name=registry_name,
            resource_group=resource_group,
            env_name=env_name,
            env_vars=env_vars
        )
        
        if url:
            deployed_urls[server_name] = url
    
    # Save deployed URLs
    urls_file = os.path.join(os.path.dirname(config_path), "deployed_mcp_urls.json")
    with open(urls_file, 'w') as f:
        json.dump(deployed_urls, f, indent=2)
    
    print("\n" + "="*50)
    print("DEPLOYMENT SUMMARY")
    print("="*50)
    print(f"Deployed: {len(deployed_urls)} containers")
    print(f"URLs saved to: {urls_file}")
    
    for name, url in deployed_urls.items():
        print(f"  {name}: {url}")
    
    print("\n📍 Next Steps:")
    print("1. Create MCP connections in Foundry portal")
    print("2. Run: python deploy_agents.py --config deployment_config.json")
    
    return deployed_urls


def main():
    parser = argparse.ArgumentParser(description="Deploy MCP servers to Azure Container Apps")
    parser.add_argument("--config", required=True, help="Path to deployment config JSON")
    parser.add_argument("--server", help="Deploy specific server only")
    args = parser.parse_args()
    
    if not os.path.exists(args.config):
        print(f"Error: Config file not found: {args.config}")
        sys.exit(1)
    
    deploy_all_containers(args.config, args.server)


if __name__ == "__main__":
    main()
