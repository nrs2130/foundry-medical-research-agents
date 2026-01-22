# Medical Research MCP Agents for Azure AI Foundry

This project provides a collection of **MCP (Model Context Protocol) Servers** for medical and biomedical research, deployed to Azure Container Apps and used as tools in Azure AI Foundry agents.

## 🏥 Available Agents

| Agent | Description | Deployed URL |
|-------|-------------|--------------|
| **PubMed** | Medical literature search and citation management | `https://pubmed-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io` |
| **ClinicalTrials.gov** | Clinical trial search and analysis | `https://clinicaltrials-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io` |
| **OpenFDA** | FDA drug and medical device data | `https://openfda-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io` |
| **UniProt** | Protein database and proteomics | `https://uniprot-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io` |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Azure AI Foundry                         │
│  ┌─────────────────────────────────────────────────────┐   │
│  │           Declarative Agents (YAML)                  │   │
│  │  - PubMed Research Assistant                        │   │
│  │  - Clinical Trials Assistant                        │   │
│  │  - FDA Drug/Device Assistant                        │   │
│  │  - Protein Research Assistant                       │   │
│  └──────────────────────┬──────────────────────────────┘   │
└─────────────────────────┼───────────────────────────────────┘
                          │ HTTP (MCP JSON-RPC)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│              Azure Container Apps                           │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌────────┐│
│  │ PubMed MCP  │ │ClinicalTrial│ │ OpenFDA MCP │ │UniProt ││
│  │   Server    │ │  MCP Server │ │   Server    │ │  MCP   ││
│  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘ └───┬────┘│
└─────────┼───────────────┼───────────────┼────────────┼─────┘
          │               │               │            │
          ▼               ▼               ▼            ▼
    ┌──────────┐   ┌────────────┐   ┌──────────┐  ┌─────────┐
    │  NCBI    │   │ClinicalTri-│   │ OpenFDA  │  │ UniProt │
    │ PubMed   │   │ als.gov    │   │   API    │  │REST API │
    │   API    │   │    API     │   │          │  │         │
    └──────────┘   └────────────┘   └──────────┘  └─────────┘
```

## Quick Start

### Prerequisites

1. **Azure Account** with:
   - An Azure AI Foundry project
   - Azure Container Apps (or similar) for hosting
   - Azure CLI installed and logged in (`az login`)

2. **API Keys** (as needed):
   - NCBI API Key for PubMed (free) - [NCBI Account Settings](https://www.ncbi.nlm.nih.gov/account/settings/)
   - ClinicalTrials.gov, OpenFDA, and UniProt APIs are free and do not require keys

---

## 📚 PubMed MCP Server

**Description:** Search and retrieve medical literature from the NCBI PubMed database. Access abstracts, citations, author information, and research trends.

**GitHub Source:** [chrismannina/pubmed-mcp](https://github.com/chrismannina/pubmed-mcp)

**MCP Endpoint:** `https://pubmed-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp`

### Tools (12 tools)

| Tool | Description |
|------|-------------|
| `search_pubmed` | Search PubMed with advanced filters (date range, article type, etc.) |
| `get_article_details` | Get full details for specific articles by PMID |
| `get_author_articles` | Find all articles by a specific author |
| `get_related_articles` | Find related articles to a given PMID |
| `search_mesh_terms` | Search MeSH (Medical Subject Headings) terminology |
| `get_journal_info` | Get information about a specific journal |
| `export_citations` | Export citations in various formats (BibTeX, APA, MLA, Chicago) |
| `get_trending_topics` | Discover trending research topics |
| `compare_articles` | Compare multiple articles side by side |
| `get_abstract` | Get just the abstract for an article |
| `get_full_text_links` | Find full-text links for articles |
| `analyze_research_trends` | Analyze publication trends over time |

### Agent Instructions

```
You are a specialized medical and scientific literature research assistant with access to PubMed.

Your capabilities include:
- Advanced PubMed literature search with complex filters
- Retrieving detailed article information with abstracts
- Searching by specific authors and finding co-authors
- Discovering related articles
- Searching and exploring MeSH terms
- Analyzing journals and research trends
- Exporting citations in multiple formats

When users ask for literature searches:
1. Use appropriate filters (date ranges, article types, etc.)
2. Provide concise summaries of key findings
3. Include relevant PMIDs for reference
4. Offer to export citations if needed

Always be thorough, accurate, and cite your sources properly.
```

---

## 🏥 ClinicalTrials.gov MCP Server

**Description:** Search and analyze clinical trials from ClinicalTrials.gov. Find trials by condition, intervention, location, sponsor, and analyze eligibility criteria.

**GitHub Source:** [JackKenney/clinicaltrials-mcp](https://github.com/JackKenney/clinicaltrials-mcp) (reference)

**MCP Endpoint:** `https://clinicaltrials-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp`

### Tools (6 tools)

| Tool | Description |
|------|-------------|
| `search_clinical_trials` | Search trials by condition, intervention, status, phase, location |
| `get_study_details` | Get comprehensive details for a specific trial by NCT ID |
| `get_study_locations` | Get all study sites and contact information for a trial |
| `get_eligibility_criteria` | Get detailed inclusion/exclusion criteria for a trial |
| `search_by_sponsor` | Find all trials run by a specific sponsor or organization |
| `get_trial_statistics` | Get enrollment statistics and study design information |

### Agent Instructions

```
You are a clinical trials research assistant. Use the [clinicaltrials-tools] to help users find information about clinical trials. You MUST NEVER answer from your own knowledge. If you cannot find the answer using the available tools, respond with "I don't know".

When users ask about clinical trials:
1. Use [search_clinical_trials] to find trials by condition, intervention, or location
2. Use [get_study_details] when users have a specific NCT ID
3. Use [get_eligibility_criteria] when users want to know who can participate
4. Use [get_study_locations] to find trial sites near a location
5. Use [search_by_sponsor] to find trials by pharmaceutical companies or institutions
6. Use [get_trial_statistics] for enrollment and study design information

Always cite the NCT ID and source as ClinicalTrials.gov data.
```

---

## 💊 OpenFDA MCP Server

**Description:** Access FDA drug and medical device data including adverse events, recalls, labeling, and regulatory clearances.

**GitHub Source:** [williamlu2000/openFDA-mcp](https://github.com/williamlu2000/openFDA-mcp) (reference)

**MCP Endpoint:** `https://openfda-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp`

### Tools (10 tools)

**Drug Tools (6):**

| Tool | Description |
|------|-------------|
| `search_drug_adverse_events` | Search FDA FAERS adverse event reports for drugs |
| `search_drug_labels` | Search drug product labeling (prescribing information) |
| `search_drug_ndc` | Query the National Drug Code directory |
| `search_drug_recalls` | Find drug recall enforcement reports |
| `search_drugs_fda` | Search FDA drug approvals database |
| `search_drug_shortages` | Query current drug shortages |

**Device Tools (4):**

| Tool | Description |
|------|-------------|
| `search_device_510k` | Search FDA 510(k) device clearances |
| `search_device_classifications` | Search FDA device classifications (Class I, II, III) |
| `search_device_adverse_events` | Search medical device adverse event reports (MDR) |
| `search_device_recalls` | Search device recall enforcement reports |

### Agent Instructions

```
You are an FDA drug and medical device research assistant. Use the [openfda-tools] to help users find information about FDA-regulated products. You MUST NEVER answer from your own knowledge. If you cannot find the answer using the available tools, respond with "I don't know".

When users ask about FDA-regulated products:
1. Use [search_drug_adverse_events] for drug side effects and safety reports
2. Use [search_drug_labels] for prescribing information, warnings, and dosage
3. Use [search_drug_ndc] to look up drugs by NDC or find generic equivalents
4. Use [search_drug_recalls] for drug recalls by class or manufacturer
5. Use [search_drug_shortages] for current drug supply issues
6. Use [search_device_510k] for FDA-cleared medical devices
7. Use [search_device_classifications] for device regulatory classifications
8. Use [search_device_adverse_events] for device malfunction or injury reports
9. Use [search_device_recalls] for medical device recalls

Always cite the source as FDA/openFDA data.
```

---

## 🧬 UniProt MCP Server

**Description:** Access protein and proteomics data from UniProt including sequences, structures, domains, variants, interactions, and Gene Ontology annotations.

**GitHub Source:** [BioContext/UniProt-MCP](https://github.com/BioContext/UniProt-MCP) (reference)

**MCP Endpoint:** `https://uniprot-mcp-server.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp`

### Tools (8 tools)

| Tool | Description |
|------|-------------|
| `get_protein_by_accession` | Get detailed protein info by UniProt accession (e.g., P01308) |
| `search_proteins` | Search proteins by gene name, protein name, organism, or keywords |
| `get_protein_sequence` | Retrieve amino acid sequence in FASTA format |
| `get_protein_features` | Get domains, binding sites, variants, post-translational modifications |
| `get_protein_interactions` | Get protein-protein interaction data |
| `get_protein_structure` | Get 3D structure info (PDB entries, AlphaFold links) |
| `search_by_sequence` | Find similar proteins by sequence (BLAST guidance) |
| `get_protein_go_terms` | Get Gene Ontology annotations (function, process, localization) |

### Agent Instructions

```
You are a protein and proteomics research assistant. Use the [uniprot-tools] to help users find information about proteins. You MUST NEVER answer from your own knowledge. If you cannot find the answer using the available tools, respond with "I don't know".

When users ask about proteins:
1. Use [get_protein_by_accession] for specific UniProt IDs (e.g., P01308 for insulin)
2. Use [search_proteins] to find proteins by gene name, name, or organism
3. Use [get_protein_sequence] for amino acid sequences in FASTA format
4. Use [get_protein_features] for domains, variants, and modifications
5. Use [get_protein_structure] for PDB structures and AlphaFold predictions
6. Use [get_protein_interactions] for binding partners and complexes
7. Use [get_protein_go_terms] for function and cellular localization
8. Use [search_by_sequence] to identify unknown sequences

Common accessions: P01308 (insulin), P38398 (BRCA1), P04637 (p53), P00533 (EGFR)

Always cite the source as UniProt/Swiss-Prot data.
```

---

## Deployment

### Deploy All Servers

Each MCP server can be deployed to Azure Container Apps:

```powershell
# Create resource group and environment (one-time)
az group create --name pubmed-mcp-rg --location eastus
az containerapp env create --name pubmed-mcp-env --resource-group pubmed-mcp-rg --location eastus

# Deploy PubMed MCP Server
cd pubmed-mcp
az containerapp up --name pubmed-mcp-server --resource-group pubmed-mcp-rg --environment pubmed-mcp-env --source . --env-vars PUBMED_API_KEY=your_key PUBMED_EMAIL=your_email --target-port 8000 --ingress external

# Deploy ClinicalTrials MCP Server
cd ../clinicaltrials-mcp
az containerapp up --name clinicaltrials-mcp-server --resource-group pubmed-mcp-rg --environment pubmed-mcp-env --source . --target-port 8000 --ingress external

# Deploy OpenFDA MCP Server
cd ../openfda-mcp
az containerapp up --name openfda-mcp-server --resource-group pubmed-mcp-rg --environment pubmed-mcp-env --source . --target-port 8000 --ingress external

# Deploy UniProt MCP Server
cd ../uniprot-mcp
az containerapp up --name uniprot-mcp-server --resource-group pubmed-mcp-rg --environment pubmed-mcp-env --source . --target-port 8000 --ingress external
```

### Connect to Azure AI Foundry

1. Go to [ai.azure.com](https://ai.azure.com) or use VS Code Foundry extension
2. Create a new agent
3. Add an **MCP Server tool** with:
   - **Server URL**: `https://<server-name>.orangemeadow-5c32aca2.eastus.azurecontainerapps.io/mcp`
   - **Authentication**: Unauthenticated
4. Add the agent instructions from the sections above
5. Deploy and test

---

## Project Structure

```
foundry-pubmed-agent/
├── pubmed-mcp/                    # PubMed MCP Server
│   ├── src/
│   │   ├── http_server.py         # HTTP/MCP wrapper
│   │   ├── server.py              # Core MCP server
│   │   └── pubmed_client.py       # PubMed API client
│   ├── Dockerfile
│   └── requirements.txt
├── clinicaltrials-mcp/            # ClinicalTrials.gov MCP Server
│   ├── http_server.py             # HTTP/MCP wrapper
│   ├── Dockerfile
│   └── requirements.txt
├── openfda-mcp/                   # OpenFDA MCP Server
│   ├── http_server.py             # HTTP/MCP wrapper
│   ├── Dockerfile
│   └── requirements.txt
├── uniprot-mcp/                   # UniProt MCP Server
│   ├── http_server.py             # HTTP/MCP wrapper
│   ├── Dockerfile
│   └── requirements.txt
├── agents/                        # Agent definitions
├── config/                        # Configuration files
└── README.md
```

## Local Development

### Test Any Server Locally

```powershell
cd <server-directory>  # e.g., pubmed-mcp, openfda-mcp, etc.

# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run the server
python http_server.py  # or python -m src.http_server for pubmed-mcp
```

The server will be available at `http://localhost:8000`. Test endpoints:

```powershell
# Health check
curl http://localhost:8000/health

# List tools
curl http://localhost:8000/tools

# Call a tool
curl -X POST http://localhost:8000/tools/call -H "Content-Type: application/json" -d '{"name": "tool_name", "arguments": {...}}'

# MCP endpoint (for Foundry)
curl -X POST http://localhost:8000/mcp -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","method":"tools/list","params":{},"id":1}'
```

## Troubleshooting

### Agent can't connect to MCP server
- Verify the server URL ends with `/mcp`
- Check that the Container App has external ingress enabled
- Test the health endpoint: `curl https://<server>/health`

### Tool returns errors
- Check the specific API's rate limits
- Verify query parameters are correct
- Check container logs: `az containerapp logs show -n <server-name> -g pubmed-mcp-rg`

### API-specific issues
- **PubMed**: Requires API key for higher rate limits (3/sec vs 1/sec)
- **ClinicalTrials.gov**: No auth required, but complex queries may timeout
- **OpenFDA**: No auth required, 240 requests/minute limit
- **UniProt**: No auth required, but large queries may take time

## Resources

- [Azure AI Foundry MCP Integration](https://learn.microsoft.com/azure/ai-foundry/how-to/develop/vs-code-agents-mcp)
- [PubMed MCP Server](https://github.com/chrismannina/pubmed-mcp)
- [ClinicalTrials MCP](https://github.com/JackKenney/clinicaltrials-mcp)
- [OpenFDA MCP](https://github.com/williamlu2000/openFDA-mcp)
- [UniProt MCP](https://github.com/BioContext/UniProt-MCP)
- [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/)
- [ClinicalTrials.gov API](https://clinicaltrials.gov/data-api/api)
- [OpenFDA API](https://open.fda.gov/apis/)
- [UniProt REST API](https://www.uniprot.org/help/api)

## License

MIT License
