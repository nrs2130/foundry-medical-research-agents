"""
OpenFDA MCP HTTP Server for Azure AI Foundry

This server provides an HTTP wrapper around the openFDA API
for use with AI Foundry's MCP tool integration.

Covers Drug and Medical Device data from the FDA.
"""
import os
import json
import asyncio
import uuid
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn
from typing import Optional, List
from datetime import datetime

app = FastAPI(title="OpenFDA MCP Server")

# Global message queue for root SSE
root_message_queue = None

# SSE session storage for MCP connections
sse_sessions = {}

# OpenFDA API base URL
OPENFDA_API_BASE = "https://api.fda.gov"

# Optional API key for higher rate limits (120k/hour vs 1k/hour)
FDA_API_KEY = os.environ.get("FDA_API_KEY")

# Tool definitions for MCP
TOOLS = [
    # ==================== DRUG TOOLS ====================
    {
        "name": "search_drug_adverse_events",
        "description": "Search FDA Adverse Event Reporting System (FAERS) data for drug side effects and adverse reactions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "drug_name": {"type": "string", "description": "Name of the drug or medication"},
                "brand_name": {"type": "string", "description": "Brand/trade name of the drug"},
                "generic_name": {"type": "string", "description": "Generic name of the drug"},
                "manufacturer": {"type": "string", "description": "Manufacturer name"},
                "reaction": {"type": "string", "description": "Adverse reaction or side effect to search for"},
                "serious_only": {"type": "boolean", "description": "Only return serious adverse events", "default": False},
                "country": {"type": "string", "description": "Country where event occurred (e.g., US)"},
                "date_from": {"type": "string", "description": "Start date (YYYYMMDD format)"},
                "date_to": {"type": "string", "description": "End date (YYYYMMDD format)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_drug_labels",
        "description": "Search drug product labeling information including indications, warnings, dosage, and prescribing information.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "brand_name": {"type": "string", "description": "Brand/trade name of the drug"},
                "generic_name": {"type": "string", "description": "Generic name of the drug"},
                "manufacturer": {"type": "string", "description": "Manufacturer name"},
                "active_ingredient": {"type": "string", "description": "Active ingredient name"},
                "indication": {"type": "string", "description": "Medical indication or condition"},
                "route": {"type": "string", "description": "Route of administration (oral, injection, topical, etc.)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_drug_ndc",
        "description": "Query the National Drug Code (NDC) directory for drug product information.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_ndc": {"type": "string", "description": "Product NDC number"},
                "proprietary_name": {"type": "string", "description": "Brand name"},
                "nonproprietary_name": {"type": "string", "description": "Generic name"},
                "labeler_name": {"type": "string", "description": "Manufacturer/labeler name"},
                "dosage_form": {"type": "string", "description": "Dosage form (tablet, capsule, injection, etc.)"},
                "route": {"type": "string", "description": "Route of administration"},
                "substance_name": {"type": "string", "description": "Active substance name"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_drug_recalls",
        "description": "Find drug recall enforcement reports from the FDA.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_description": {"type": "string", "description": "Product description"},
                "recalling_firm": {"type": "string", "description": "Name of recalling firm"},
                "classification": {"type": "string", "description": "Recall classification: Class I, Class II, or Class III"},
                "status": {"type": "string", "description": "Recall status (Ongoing, Completed, Terminated)"},
                "reason_for_recall": {"type": "string", "description": "Reason for the recall"},
                "state": {"type": "string", "description": "State (e.g., CA, NY)"},
                "country": {"type": "string", "description": "Country"},
                "date_from": {"type": "string", "description": "Start date (YYYYMMDD)"},
                "date_to": {"type": "string", "description": "End date (YYYYMMDD)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_drugs_fda",
        "description": "Search the Drugs@FDA database for FDA-approved drug products.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sponsor_name": {"type": "string", "description": "Sponsor/applicant name (e.g., Pfizer)"},
                "application_number": {"type": "string", "description": "FDA application number (NDA/ANDA)"},
                "brand_name": {"type": "string", "description": "Brand/trade name"},
                "generic_name": {"type": "string", "description": "Generic name"},
                "active_ingredient": {"type": "string", "description": "Active ingredient"},
                "dosage_form": {"type": "string", "description": "Dosage form"},
                "marketing_status": {"type": "string", "description": "Marketing status"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_drug_shortages",
        "description": "Query current drug shortages reported to the FDA.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_name": {"type": "string", "description": "Product name"},
                "generic_name": {"type": "string", "description": "Generic name"},
                "brand_name": {"type": "string", "description": "Brand name"},
                "active_ingredient": {"type": "string", "description": "Active ingredient"},
                "dosage_form": {"type": "string", "description": "Dosage form"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    # ==================== DEVICE TOOLS ====================
    {
        "name": "search_device_510k",
        "description": "Search FDA 510(k) premarket notification clearances for medical devices.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "device_name": {"type": "string", "description": "Name of the medical device"},
                "applicant": {"type": "string", "description": "Applicant company name"},
                "product_code": {"type": "string", "description": "FDA product code"},
                "clearance_type": {"type": "string", "description": "Type of 510(k) clearance"},
                "decision_date_from": {"type": "string", "description": "Decision date from (YYYYMMDD)"},
                "decision_date_to": {"type": "string", "description": "Decision date to (YYYYMMDD)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_device_classifications",
        "description": "Search FDA device classifications (Class I, II, III) and regulatory information.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "device_name": {"type": "string", "description": "Name of the medical device"},
                "device_class": {"type": "string", "description": "Device class: 1, 2, or 3"},
                "medical_specialty": {"type": "string", "description": "Medical specialty"},
                "product_code": {"type": "string", "description": "FDA product code"},
                "regulation_number": {"type": "string", "description": "FDA regulation number"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_device_adverse_events",
        "description": "Search FDA medical device adverse event reports (MDR - Medical Device Reports).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "device_name": {"type": "string", "description": "Name of the medical device"},
                "brand_name": {"type": "string", "description": "Brand name of the device"},
                "manufacturer": {"type": "string", "description": "Device manufacturer name"},
                "product_code": {"type": "string", "description": "FDA product code"},
                "event_type": {"type": "string", "description": "Type of adverse event"},
                "date_from": {"type": "string", "description": "Event date from (YYYYMMDD)"},
                "date_to": {"type": "string", "description": "Event date to (YYYYMMDD)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    },
    {
        "name": "search_device_recalls",
        "description": "Search FDA medical device recall enforcement reports.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_description": {"type": "string", "description": "Product description or name"},
                "recalling_firm": {"type": "string", "description": "Name of the recalling firm"},
                "classification": {"type": "string", "description": "Recall classification: Class I, II, or III"},
                "status": {"type": "string", "description": "Recall status"},
                "product_code": {"type": "string", "description": "FDA product code"},
                "date_from": {"type": "string", "description": "Recall date from (YYYYMMDD)"},
                "date_to": {"type": "string", "description": "Recall date to (YYYYMMDD)"},
                "limit": {"type": "integer", "description": "Maximum results (1-100)", "default": 10}
            }
        }
    }
]


def build_search_query(args: dict, field_mapping: dict) -> str:
    """Build openFDA search query string from arguments."""
    query_parts = []
    
    for arg_name, field_name in field_mapping.items():
        if args.get(arg_name):
            value = args[arg_name]
            # Handle boolean
            if isinstance(value, bool):
                value = "true" if value else "false"
            # Escape special characters and wrap in quotes if contains spaces
            value = str(value).replace('"', '\\"')
            if " " in value:
                query_parts.append(f'{field_name}:"{value}"')
            else:
                query_parts.append(f'{field_name}:{value}')
    
    return " AND ".join(query_parts) if query_parts else ""


async def call_openfda_api(endpoint: str, search: str = "", limit: int = 10) -> dict:
    """Call the openFDA API."""
    params = {"limit": min(limit, 100)}
    
    if search:
        params["search"] = search
    
    if FDA_API_KEY:
        params["api_key"] = FDA_API_KEY
    
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{OPENFDA_API_BASE}{endpoint}",
            params=params,
            timeout=30.0
        )
        response.raise_for_status()
        return response.json()


# ==================== DRUG HANDLERS ====================

async def search_drug_adverse_events(args: dict) -> dict:
    """Search FDA Adverse Event Reporting System (FAERS)."""
    field_mapping = {
        "drug_name": "patient.drug.medicinalproduct",
        "brand_name": "patient.drug.openfda.brand_name",
        "generic_name": "patient.drug.openfda.generic_name",
        "manufacturer": "patient.drug.openfda.manufacturer_name",
        "reaction": "patient.reaction.reactionmeddrapt",
        "country": "occurcountry",
    }
    
    search = build_search_query(args, field_mapping)
    
    # Add serious filter
    if args.get("serious_only"):
        serious_filter = "serious:1"
        search = f"{search} AND {serious_filter}" if search else serious_filter
    
    # Add date range
    if args.get("date_from") or args.get("date_to"):
        date_from = args.get("date_from", "19000101")
        date_to = args.get("date_to", datetime.now().strftime("%Y%m%d"))
        date_filter = f"receivedate:[{date_from} TO {date_to}]"
        search = f"{search} AND {date_filter}" if search else date_filter
    
    data = await call_openfda_api("/drug/event.json", search, args.get("limit", 10))
    
    results = []
    for event in data.get("results", []):
        drugs = event.get("patient", {}).get("drug", [])
        reactions = event.get("patient", {}).get("reaction", [])
        
        results.append({
            "safetyReportId": event.get("safetyreportid"),
            "receiveDate": event.get("receivedate"),
            "serious": event.get("serious"),
            "seriousReason": {
                "death": event.get("seriousnessdeath"),
                "lifeThreatening": event.get("seriousnesslifethreatening"),
                "hospitalization": event.get("seriousnesshospitalization"),
                "disability": event.get("seriousnessdisabling"),
            },
            "drugs": [{"name": d.get("medicinalproduct"), "indication": d.get("drugindication")} for d in drugs[:5]],
            "reactions": [r.get("reactionmeddrapt") for r in reactions[:10]],
            "country": event.get("occurcountry")
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "adverseEvents": results
    }


async def search_drug_labels(args: dict) -> dict:
    """Search drug product labeling."""
    field_mapping = {
        "brand_name": "openfda.brand_name",
        "generic_name": "openfda.generic_name",
        "manufacturer": "openfda.manufacturer_name",
        "active_ingredient": "active_ingredient",
        "indication": "indications_and_usage",
        "route": "openfda.route",
    }
    
    search = build_search_query(args, field_mapping)
    data = await call_openfda_api("/drug/label.json", search, args.get("limit", 10))
    
    results = []
    for label in data.get("results", []):
        openfda = label.get("openfda", {})
        results.append({
            "brandName": openfda.get("brand_name", [None])[0] if openfda.get("brand_name") else None,
            "genericName": openfda.get("generic_name", [None])[0] if openfda.get("generic_name") else None,
            "manufacturer": openfda.get("manufacturer_name", [None])[0] if openfda.get("manufacturer_name") else None,
            "route": openfda.get("route", []),
            "substanceName": openfda.get("substance_name", []),
            "indicationsAndUsage": label.get("indications_and_usage", [None])[0][:500] if label.get("indications_and_usage") else None,
            "warnings": label.get("warnings", [None])[0][:500] if label.get("warnings") else None,
            "dosageAndAdministration": label.get("dosage_and_administration", [None])[0][:500] if label.get("dosage_and_administration") else None,
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "drugLabels": results
    }


async def search_drug_ndc(args: dict) -> dict:
    """Search National Drug Code directory."""
    field_mapping = {
        "product_ndc": "product_ndc",
        "proprietary_name": "brand_name",
        "nonproprietary_name": "generic_name",
        "labeler_name": "labeler_name",
        "dosage_form": "dosage_form",
        "route": "route",
        "substance_name": "active_ingredients.name",
    }
    
    search = build_search_query(args, field_mapping)
    data = await call_openfda_api("/drug/ndc.json", search, args.get("limit", 10))
    
    results = []
    for ndc in data.get("results", []):
        results.append({
            "productNdc": ndc.get("product_ndc"),
            "brandName": ndc.get("brand_name"),
            "genericName": ndc.get("generic_name"),
            "labelerName": ndc.get("labeler_name"),
            "dosageForm": ndc.get("dosage_form"),
            "route": ndc.get("route", []),
            "activeIngredients": ndc.get("active_ingredients", []),
            "marketingCategory": ndc.get("marketing_category"),
            "productType": ndc.get("product_type"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "ndcProducts": results
    }


async def search_drug_recalls(args: dict) -> dict:
    """Search drug recall enforcement reports."""
    field_mapping = {
        "product_description": "product_description",
        "recalling_firm": "recalling_firm",
        "classification": "classification",
        "status": "status",
        "reason_for_recall": "reason_for_recall",
        "state": "state",
        "country": "country",
    }
    
    search = build_search_query(args, field_mapping)
    
    # Add date range
    if args.get("date_from") or args.get("date_to"):
        date_from = args.get("date_from", "19000101")
        date_to = args.get("date_to", datetime.now().strftime("%Y%m%d"))
        date_filter = f"report_date:[{date_from} TO {date_to}]"
        search = f"{search} AND {date_filter}" if search else date_filter
    
    data = await call_openfda_api("/drug/enforcement.json", search, args.get("limit", 10))
    
    results = []
    for recall in data.get("results", []):
        results.append({
            "recallNumber": recall.get("recall_number"),
            "recallingFirm": recall.get("recalling_firm"),
            "classification": recall.get("classification"),
            "status": recall.get("status"),
            "productDescription": recall.get("product_description"),
            "reasonForRecall": recall.get("reason_for_recall"),
            "recallInitiationDate": recall.get("recall_initiation_date"),
            "city": recall.get("city"),
            "state": recall.get("state"),
            "country": recall.get("country"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "drugRecalls": results
    }


async def search_drugs_fda(args: dict) -> dict:
    """Search Drugs@FDA approved products."""
    field_mapping = {
        "sponsor_name": "sponsor_name",
        "application_number": "application_number",
        "brand_name": "products.brand_name",
        "generic_name": "openfda.generic_name",
        "active_ingredient": "products.active_ingredients.name",
        "dosage_form": "products.dosage_form",
        "marketing_status": "products.marketing_status",
    }
    
    search = build_search_query(args, field_mapping)
    data = await call_openfda_api("/drug/drugsfda.json", search, args.get("limit", 10))
    
    results = []
    for drug in data.get("results", []):
        products = drug.get("products", [])
        results.append({
            "applicationNumber": drug.get("application_number"),
            "sponsorName": drug.get("sponsor_name"),
            "products": [{
                "brandName": p.get("brand_name"),
                "activeIngredients": p.get("active_ingredients", []),
                "dosageForm": p.get("dosage_form"),
                "route": p.get("route"),
                "marketingStatus": p.get("marketing_status"),
            } for p in products[:3]],
            "submissions": len(drug.get("submissions", [])),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "approvedDrugs": results
    }


async def search_drug_shortages(args: dict) -> dict:
    """Search drug shortages."""
    field_mapping = {
        "product_name": "product_name",
        "generic_name": "generic_name",
        "brand_name": "brand_name",
        "active_ingredient": "active_ingredient",
        "dosage_form": "dosage_form",
    }
    
    search = build_search_query(args, field_mapping)
    data = await call_openfda_api("/drug/shortages.json", search, args.get("limit", 10))
    
    results = []
    for shortage in data.get("results", []):
        results.append({
            "productName": shortage.get("product_name"),
            "genericName": shortage.get("generic_name"),
            "brandName": shortage.get("brand_name"),
            "dosageForm": shortage.get("dosage_form"),
            "shortageStatus": shortage.get("shortage_status"),
            "initialPostingDate": shortage.get("initial_posting_date"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "drugShortages": results
    }


# ==================== DEVICE HANDLERS ====================

async def search_device_510k(args: dict) -> dict:
    """Search FDA 510(k) clearances."""
    field_mapping = {
        "device_name": "device_name",
        "applicant": "applicant",
        "product_code": "product_code",
        "clearance_type": "clearance_type",
    }
    
    search = build_search_query(args, field_mapping)
    
    # Add date range
    if args.get("decision_date_from") or args.get("decision_date_to"):
        date_from = args.get("decision_date_from", "19000101")
        date_to = args.get("decision_date_to", datetime.now().strftime("%Y%m%d"))
        date_filter = f"decision_date:[{date_from} TO {date_to}]"
        search = f"{search} AND {date_filter}" if search else date_filter
    
    data = await call_openfda_api("/device/510k.json", search, args.get("limit", 10))
    
    results = []
    for device in data.get("results", []):
        results.append({
            "kNumber": device.get("k_number"),
            "deviceName": device.get("device_name"),
            "applicant": device.get("applicant"),
            "productCode": device.get("product_code"),
            "clearanceType": device.get("clearance_type"),
            "decisionDate": device.get("decision_date"),
            "decisionDescription": device.get("decision_description"),
            "statementOrSummary": device.get("statement_or_summary"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "clearances510k": results
    }


async def search_device_classifications(args: dict) -> dict:
    """Search FDA device classifications."""
    field_mapping = {
        "device_name": "device_name",
        "device_class": "device_class",
        "medical_specialty": "medical_specialty_description",
        "product_code": "product_code",
        "regulation_number": "regulation_number",
    }
    
    search = build_search_query(args, field_mapping)
    data = await call_openfda_api("/device/classification.json", search, args.get("limit", 10))
    
    results = []
    for device in data.get("results", []):
        results.append({
            "deviceName": device.get("device_name"),
            "deviceClass": device.get("device_class"),
            "medicalSpecialty": device.get("medical_specialty_description"),
            "productCode": device.get("product_code"),
            "regulationNumber": device.get("regulation_number"),
            "definition": device.get("definition"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "deviceClassifications": results
    }


async def search_device_adverse_events(args: dict) -> dict:
    """Search FDA device adverse events (MDR)."""
    field_mapping = {
        "device_name": "device.generic_name",
        "brand_name": "device.brand_name",
        "manufacturer": "device.manufacturer_d_name",
        "product_code": "device.device_report_product_code",
        "event_type": "event_type",
    }
    
    search = build_search_query(args, field_mapping)
    
    # Add date range
    if args.get("date_from") or args.get("date_to"):
        date_from = args.get("date_from", "19000101")
        date_to = args.get("date_to", datetime.now().strftime("%Y%m%d"))
        date_filter = f"date_received:[{date_from} TO {date_to}]"
        search = f"{search} AND {date_filter}" if search else date_filter
    
    data = await call_openfda_api("/device/event.json", search, args.get("limit", 10))
    
    results = []
    for event in data.get("results", []):
        devices = event.get("device", [])
        results.append({
            "reportNumber": event.get("report_number"),
            "eventType": event.get("event_type"),
            "dateReceived": event.get("date_received"),
            "devices": [{
                "brandName": d.get("brand_name"),
                "genericName": d.get("generic_name"),
                "manufacturer": d.get("manufacturer_d_name"),
            } for d in devices[:3]],
            "eventDescription": event.get("mdr_text", [{}])[0].get("text", "")[:500] if event.get("mdr_text") else None,
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "deviceAdverseEvents": results
    }


async def search_device_recalls(args: dict) -> dict:
    """Search FDA device recalls."""
    field_mapping = {
        "product_description": "product_description",
        "recalling_firm": "recalling_firm",
        "classification": "classification",
        "status": "status",
        "product_code": "product_code",
    }
    
    search = build_search_query(args, field_mapping)
    
    # Add date range
    if args.get("date_from") or args.get("date_to"):
        date_from = args.get("date_from", "19000101")
        date_to = args.get("date_to", datetime.now().strftime("%Y%m%d"))
        date_filter = f"recall_initiation_date:[{date_from} TO {date_to}]"
        search = f"{search} AND {date_filter}" if search else date_filter
    
    data = await call_openfda_api("/device/enforcement.json", search, args.get("limit", 10))
    
    results = []
    for recall in data.get("results", []):
        results.append({
            "recallNumber": recall.get("recall_number"),
            "recallingFirm": recall.get("recalling_firm"),
            "classification": recall.get("classification"),
            "status": recall.get("status"),
            "productDescription": recall.get("product_description"),
            "reasonForRecall": recall.get("reason_for_recall"),
            "recallInitiationDate": recall.get("recall_initiation_date"),
            "city": recall.get("city"),
            "state": recall.get("state"),
        })
    
    return {
        "totalResults": data.get("meta", {}).get("results", {}).get("total", 0),
        "resultsShown": len(results),
        "deviceRecalls": results
    }


# Tool dispatcher
TOOL_HANDLERS = {
    "search_drug_adverse_events": search_drug_adverse_events,
    "search_drug_labels": search_drug_labels,
    "search_drug_ndc": search_drug_ndc,
    "search_drug_recalls": search_drug_recalls,
    "search_drugs_fda": search_drugs_fda,
    "search_drug_shortages": search_drug_shortages,
    "search_device_510k": search_device_510k,
    "search_device_classifications": search_device_classifications,
    "search_device_adverse_events": search_device_adverse_events,
    "search_device_recalls": search_device_recalls,
}


@app.get("/health")
@app.get("/healthz")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "apiKeyConfigured": FDA_API_KEY is not None}


# =============================================================================
# Root SSE endpoint for Azure AI Foundry MCP integration
# =============================================================================

@app.get("/")
async def root_sse(request: Request):
    """Root endpoint that serves SSE for MCP communication."""
    global root_message_queue
    root_message_queue = asyncio.Queue()
    
    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(root_message_queue.get(), timeout=30.0)
                    yield f"event: message\ndata: {json.dumps(message)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/")
async def root_post(request: Request):
    """Handle JSON-RPC messages posted to root."""
    global root_message_queue
    
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "openfda-mcp-server", "version": "1.0.0"}
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if tool_name not in TOOL_HANDLERS:
                response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}, "id": request_id}
            else:
                tool_result = await TOOL_HANDLERS[tool_name](arguments)
                result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown method: {method}"}, "id": request_id}
            if root_message_queue:
                await root_message_queue.put(response)
                return JSONResponse(content={"status": "accepted"}, status_code=202)
            return JSONResponse(content=response)
        
        response = {"jsonrpc": "2.0", "result": result, "id": request_id}
        
        if root_message_queue:
            await root_message_queue.put(response)
            return JSONResponse(content={"status": "accepted"}, status_code=202)
        return JSONResponse(content=response)
        
    except Exception as e:
        return JSONResponse(content={"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": None})


# =============================================================================
# /sse endpoint - Standard MCP SSE Transport Protocol for Azure AI Foundry
# =============================================================================

@app.get("/sse")
async def sse_endpoint(request: Request):
    """SSE endpoint implementing MCP SSE transport protocol for Foundry."""
    session_id = str(uuid.uuid4())
    message_queue = asyncio.Queue()
    sse_sessions[session_id] = message_queue
    
    host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
    scheme = request.headers.get("x-forwarded-proto", "https")
    message_endpoint = f"{scheme}://{host}/sse/message/{session_id}"
    
    async def event_generator():
        try:
            yield f"event: endpoint\ndata: {message_endpoint}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(message_queue.get(), timeout=30.0)
                    yield f"event: message\ndata: {json.dumps(message)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            if session_id in sse_sessions:
                del sse_sessions[session_id]
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/sse/message/{session_id}")
async def sse_message_handler(session_id: str, request: Request):
    """Handle JSON-RPC messages for an SSE session."""
    if session_id not in sse_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    message_queue = sse_sessions[session_id]
    
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "openfda-mcp-server", "version": "1.0.0"}
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if tool_name not in TOOL_HANDLERS:
                response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}, "id": request_id}
                await message_queue.put(response)
                return JSONResponse(content={"status": "accepted"}, status_code=202)
            tool_result = await TOOL_HANDLERS[tool_name](arguments)
            result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            response = {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Unknown method: {method}"}, "id": request_id}
            await message_queue.put(response)
            return JSONResponse(content={"status": "accepted"}, status_code=202)
        
        response = {"jsonrpc": "2.0", "result": result, "id": request_id}
        await message_queue.put(response)
        return JSONResponse(content={"status": "accepted"}, status_code=202)
        
    except Exception as e:
        return JSONResponse(content={"jsonrpc": "2.0", "error": {"code": -32603, "message": str(e)}, "id": None})


@app.get("/tools")
async def list_tools():
    """List available MCP tools."""
    return {"tools": TOOLS}


@app.post("/tools/call")
async def call_tool(request: Request):
    """Call an MCP tool."""
    try:
        body = await request.json()
        tool_name = body.get("name")
        arguments = body.get("arguments", {})
        
        if tool_name not in TOOL_HANDLERS:
            return JSONResponse(
                status_code=400,
                content={"error": f"Unknown tool: {tool_name}"}
            )
        
        result = await TOOL_HANDLERS[tool_name](arguments)
        return {"result": result}
    
    except httpx.HTTPStatusError as e:
        return JSONResponse(
            status_code=e.response.status_code,
            content={"error": f"OpenFDA API error: {str(e)}"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """
    MCP JSON-RPC endpoint for Foundry compatibility.
    """
    try:
        body = await request.json()
        method = body.get("method")
        params = body.get("params", {})
        request_id = body.get("id")
        
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "openfda-mcp-server", "version": "1.0.0"}
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            
            if tool_name not in TOOL_HANDLERS:
                return JSONResponse(content={
                    "jsonrpc": "2.0",
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                    "id": request_id
                })
            
            tool_result = await TOOL_HANDLERS[tool_name](arguments)
            result = {"content": [{"type": "text", "text": json.dumps(tool_result, indent=2)}]}
        else:
            return JSONResponse(content={
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": f"Unknown method: {method}"},
                "id": request_id
            })
        
        return JSONResponse(content={"jsonrpc": "2.0", "result": result, "id": request_id})
    
    except Exception as e:
        return JSONResponse(content={
            "jsonrpc": "2.0",
            "error": {"code": -32603, "message": str(e)},
            "id": body.get("id") if 'body' in dir() else None
        })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
