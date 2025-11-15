import os
from typing import List, Any, Dict

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import logging
logging.basicConfig(level=logging.DEBUG)

# Optional LangChain/OpenAI support (used as a fallback generator)
try:
    from langchain.chat_models import ChatOpenAI
    from langchain.prompts import PromptTemplate
    from langchain.chains import LLMChain
    from langchain.output_parsers import PydanticOutputParser
    langchain_available = True
except Exception:
    langchain_available = False


app = FastAPI(
    title="Utility SOW API",
    version="1.0.0",
    description="Backend service to generate Statement of Work (SOW) drafts for utility clients.",
)

# ----- CORS (for Streamlit front-end running separately) -----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten this in prod (e.g., ["http://localhost:8501"])
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----- Constants -----
SOW_SECTIONS: List[str] = [
    "Project Overview",
    "Scope of Services",
    "Deliverables",
    "Timeline and Milestones",
    "Roles & Responsibilities",
    "Assumptions",
    "Pricing Model",
    "Project Management Methodology",
    "Travel Terms",
    "Training",
    "Data Conversion",
    "Post-Go-Live Support",
]


# Short module-specific templates for selected SOW sections.
# These are appended to the generated section text when the corresponding module is selected.
MODULE_SECTION_TEMPLATES = {
    "CIS": {
        "Project Management Methodology": (
            "CIS delivery will include dedicated billing integration sprints, end-to-end billing\n"
            "validation gates, and a billing cutover rehearsal. Regular billing working group\n"
            "sessions are scheduled with client billing SMEs."
        ),
        "Travel Terms": (
            "On-site billing cutover and reconciliation activities will require targeted travel\n"
            "for 2-4 days per site; travel will be scheduled around billing cycles to minimize\n"
            "impact."
        ),
        "Training": (
            "Provide hands-on billing and customer management training for billing operators,\n"
            "including train-the-trainer sessions and billing reconciliation workshops."
        ),
        "Data Conversion": (
            "Data conversion focuses on customer and billing account migration, mapping of\n"
            "billing codes, and reconciliation processes to ensure bill continuity."
        ),
    },
    "ERP": {
        "Project Management Methodology": (
            "ERP workstreams will align financial and procurement tracks with dedicated\n"
            "retrospectives and integration checkpoints to the CIS and external systems."
        ),
        "Travel Terms": (
            "ERP workshops and month-end close activities may require on-site presence for\n"
            "stakeholder alignment; typical visits are 1-3 days."
        ),
        "Training": (
            "Deliver role-based ERP training for finance and procurement users, including\n"
            "process-focused labs and configuration walkthroughs."
        ),
        "Data Conversion": (
            "ERP conversion covers GL, AP/AR, vendor, and master data. Validation includes\n"
            "trial balances and reconciliation reports to validate financial integrity."
        ),
    },
    "WMS": {
        "Project Management Methodology": (
            "WMS delivery includes inventory reconciliation milestones, integration testing\n"
            "with fulfillment systems, and cutover windows coordinated with operations."
        ),
        "Travel Terms": (
            "On-site configuration and go-live support for WMS may require logistics\n"
            "validation visits; travel to warehouse sites is estimated per site."
        ),
        "Training": (
            "Provide operator and supervisor training covering inbound/outbound processes,\n"
            "picking strategies, and exception handling."
        ),
        "Data Conversion": (
            "Migrate inventory master, locations, and transaction history with cycle count\n"
            "validation and reconciliation sampling."
        ),
    },
    "HCM": {
        "Project Management Methodology": (
            "HCM stream includes HR process workshops, change management sessions, and a\n"
            "stakeholder engagement plan focused on employee lifecycle events."
        ),
        "Travel Terms": (
            "On-site workshops for HR stakeholders are expected; travel time is typically\n"
            "1-2 days per major workshop."
        ),
        "Training": (
            "Deliver role-based training for HR administrators and managers, plus HR\n"
            "process documentation and job-aid materials."
        ),
        "Data Conversion": (
            "Migrate employee master, payroll mappings, and historical records with\n"
            "privacy-preserving validation and reconciliation steps."
        ),
    },
}


def get_module_section_templates(selected_modules: List[str]) -> Dict[str, str]:
    """Aggregate module-specific section text for the requested modules.

    Returns a mapping of section title -> appended text. If multiple modules
    provide text for the same section, they are concatenated with spacing.
    """
    agg: Dict[str, str] = {}
    for m in selected_modules or []:
        m_key = m.strip()
        if not m_key:
            continue
        # Match case-insensitively to keys in MODULE_SECTION_TEMPLATES
        matched = None
        for k in MODULE_SECTION_TEMPLATES.keys():
            if k.lower() == m_key.lower():
                matched = k
                break
        if not matched:
            continue
        for section, text in MODULE_SECTION_TEMPLATES[matched].items():
            if section in agg:
                agg[section] = agg[section] + "\n\n" + text
            else:
                agg[section] = text
    return agg



# ----- Models -----
class SOWRequest(BaseModel):
    utility_type: str = Field(..., example="Electric")
    deployment_model: str = Field(..., example="Cloud")
    modules: List[str] = Field(default_factory=list, example=["CIS", "ERP"])
    timeline: str = Field(
        ...,
        example="12 months implementation + 3 months post-go-live support",
    )
    scope: str = Field(
        "",
        example="Implementation of CIS and ERP with integrations to legacy billing systems.",
    )


class SOWResponse(BaseModel):
    utility_type: str
    deployment_model: str
    modules: List[str]
    timeline: str
    scope: str
    sections: List[str]
    # Detailed content per section (section title -> markdown/text)
    section_contents: Dict[str, str] = Field(default_factory=dict)


# ----- Core logic (reusable from Streamlit or other services) -----
def build_sow(request: SOWRequest) -> SOWResponse:
    """
    Build a SOWResponse from the incoming request.
    If you later add AI / Langflow logic, plug it in here.
    """
    # Create simple templated content for each SOW section so the app has
    # a useful draft even when Langflow is not configured.
    contents: Dict[str, str] = {}
    modules_str = ", ".join(request.modules) if request.modules else "None selected"
    for sec in SOW_SECTIONS:
        if sec == "Project Overview":
            contents[sec] = (
                f"This project implements {modules_str} for a {request.utility_type} utility using a "
                f"{request.deployment_model} deployment. The goal is to deliver a modernized system that "
                f"meets the client's business and technical requirements."
            )
        elif sec == "Scope of Services":
            contents[sec] = (
                f"Provide implementation services for the selected modules ({modules_str}), integrations, "
                f"testing, training, and knowledge transfer as described in the detailed deliverables."
            )
        elif sec == "Deliverables":
            contents[sec] = (
                "Configuration, integration code, test plans, user documentation, training materials, "
                "and a cutover plan to move to production."
            )
        elif sec == "Timeline and Milestones":
            contents[sec] = (
                f"Estimated timeline: {request.timeline}. Key milestones include design, build, test, "
                "and go-live. Detailed milestone dates will be agreed during project kickoff."
            )
        elif sec == "Roles & Responsibilities":
            contents[sec] = (
                "Define roles for project sponsor, project manager, technical leads, integration team, "
                "and vendor resources. Responsibilities will be aligned during initiation."
            )
        elif sec == "Assumptions":
            contents[sec] = (
                "Assume availability of key client resources, access to systems for integration, and timely "
                "decision-making. Any changes may affect schedule and cost."
            )
        elif sec == "Pricing Model":
            contents[sec] = (
                "Pricing is provided as a time-and-materials estimate with an itemized breakdown, or as a "
                "fixed-price proposal for clearly scoped work. Exact model to be agreed."
            )
        elif sec == "Project Management Methodology":
            contents[sec] = (
                "Use an agile delivery approach with incremental sprints, regular demos, and a change control "
                "process for scope adjustments."
            )
        elif sec == "Travel Terms":
            contents[sec] = (
                "On-site activities will be coordinated in advance; travel expenses billed per company policy. "
                "Remote work will be used where practical."
            )
        elif sec == "Training":
            contents[sec] = (
                "Deliver role-based training sessions, train-the-trainer materials, and recorded sessions for "
                "ongoing reference."
            )
        elif sec == "Data Conversion":
            contents[sec] = (
                "Perform analysis of source data, mapping, cleansing, and validated conversion to the new system. "
                "Conversion scripts and validation reports will be delivered."
            )
        elif sec == "Post-Go-Live Support":
            contents[sec] = (
                "Provide hypercare support for a defined period post go-live including issue triage, fixes, "
                "and knowledge transfer to operations teams."
            )
        else:
            contents[sec] = "Details to be provided."

    # Append any module-specific templates to the generated sections
    module_templates = get_module_section_templates(request.modules)
    for sec, extra in module_templates.items():
        if sec in contents and extra:
            contents[sec] = contents[sec] + "\n\n" + extra

    return SOWResponse(
        utility_type=request.utility_type,
        deployment_model=request.deployment_model,
        modules=request.modules,
        timeline=request.timeline,
        scope=request.scope,
        sections=SOW_SECTIONS,
        section_contents=contents,
    )



def generate_sow_with_langchain(request: SOWRequest) -> SOWResponse:
    """
    Use LangChain (ChatOpenAI) to generate a structured SOWResponse.
    Requires `langchain` and `OPENAI_API_KEY` to be configured in the environment.
    Returns a SOWResponse instance parsed via PydanticOutputParser.
    """
    if not langchain_available:
        raise RuntimeError("LangChain not installed. Install 'langchain' to use OpenAI fallback.")

    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise RuntimeError("OPENAI_API_KEY not set in environment")

    # Prepare a Pydantic output parser so the model output maps to our SOWResponse model.
    parser = PydanticOutputParser(pydantic_object=SOWResponse)

    sections_list = ", ".join(SOW_SECTIONS)

    def build_context_enrichment(req: SOWRequest) -> str:
        """Build a short context-enrichment string to help the LLM tailor outputs.

        This highlights utility-specific considerations, deployment implications,
        module-level impacts, and scale inferred from the scope text.
        """
        parts: List[str] = []
        # Utility-specific
        parts.append(f"Utility type: {req.utility_type}.")

        # Deployment considerations
        parts.append(f"Deployment model: {req.deployment_model}. Consider security, connectivity, and infra requirements.")

        # Module impacts
        if req.modules:
            mod_notes = []
            for m in req.modules:
                m_lower = m.lower()
                if "cis" in m_lower:
                    mod_notes.append("CIS: billing, customer data model, and billing integration workstreams")
                elif "erp" in m_lower:
                    mod_notes.append("ERP: financials, procurement, and master data alignment")
                elif "scada" in m_lower:
                    mod_notes.append("SCADA: OT/IT integration, security, and real-time monitoring")
                elif "mdm" in m_lower:
                    mod_notes.append("MDM: device and meter identity, data validation and cleansing")
                elif "wms" in m_lower:
                    mod_notes.append("WMS: inventory and logistics integration")
                elif "hcm" in m_lower:
                    mod_notes.append("HCM: HR processes, training, and change management for staff")
                else:
                    mod_notes.append(f"{m}: standard implementation considerations")
            parts.append("Module considerations: " + "; ".join(mod_notes) + ".")
        else:
            parts.append("No modules selected.")

        # Infer scale from scope keywords
        scope_lower = (req.scope or "").lower()
        if any(k in scope_lower for k in ("enterprise", "company-wide", "global")):
            parts.append("Scale: Enterprise-level deployment — plan for extensive integrations, stakeholders, and change management.")
        elif any(k in scope_lower for k in ("regional", "pilot", "phase")):
            parts.append("Scale: Regional or phased deployment — consider phased rollouts and cutover windows.")
        else:
            parts.append("Scale: Standard implementation level; adjust if scope indicates pilot or enterprise-wide rollout.")

        return " ".join(parts)

    context_enrichment = build_context_enrichment(request)

    # Few-shot examples to guide the LLM toward differentiated outputs.
    few_shot_examples = (
        "EXAMPLE 1 (Enterprise scope):\n"
        "Input: utility_type=Electric, deployment_model=Cloud, modules=CIS,ERP, "
        "timeline=24 months, scope=Enterprise-wide migration\n"
        "Project Overview example: This enterprise-level initiative will modernize billing (CIS) and financial systems (ERP) "
        "across the utility's entire service territory. Governance includes steering committee, PMO, and multi-vendor coordination.\n"
        "Timeline and Milestones example: 24 months: Phase 1 (months 1-8) design & vendor setup; Phase 2 (months 9-16) build & integration; "
        "Phase 3 (months 17-20) UAT & cutover; Phase 4 (months 21-24) hypercare & optimization. Quarterly steering reviews.\n\n"
        "EXAMPLE 2 (Pilot/Regional scope):\n"
        "Input: utility_type=Water, deployment_model=On-Premises, modules=SCADA,MDM, "
        "timeline=6 months, scope=Pilot deployment for one region\n"
        "Project Overview example: This regional pilot will implement SCADA and meter data management (MDM) for a single service area, "
        "reducing scope and allowing faster time-to-value. Success will inform broader rollout.\n"
        "Timeline and Milestones example: 6 months: Month 1 kickoff & design; Months 2-3 build & test; Month 4 UAT with regional team; "
        "Month 5 cutover; Month 6 stabilization. Weekly standups with pilot stakeholders.\n\n"
    )

    # The prompt now includes a Context section and few-shot examples to tailor each section.
    template = (
        "You are an assistant that produces a JSON object matching the following Pydantic model. "
        "Ensure the output is valid JSON and matches the model exactly.\n"
        "Model fields: utility_type (str), deployment_model (str), modules (list[str]), timeline (str), "
        "scope (str), sections (list[str]), section_contents (mapping of section title to text).\n\n"
        "Few-shot examples (use these to understand how scope affects content depth and complexity):\n"
        "{few_shot}\n"
        "Context (use this to make the SOW specific and avoid generic text):\n{context}\n\n"
        "Module-specific guidance (append these short templates where relevant):\n{module_templates}\n\n"
        "Inputs:\nutility_type: {utility_type}\ndeployment_model: {deployment_model}\nmodules: {modules}\n"
        "timeline: {timeline}\nscope: {scope}\n\nSections (expected): {sections}\n\n"
        "Instructions:\n"
        "- Study the examples above to see how Enterprise scopes differ from Pilot/Regional scopes in depth, governance, and timeline detail.\n"
        "- Use the Context to emphasize module-specific and deployment-specific considerations.\n"
        "- For each section, produce focused, differentiated content that reflects the scope scale and selected modules.\n"
        "- Enterprise: emphasize governance, multi-team coordination, phase gates, vendor management, and risk mitigation.\n"
        "- Pilot/Regional: emphasize focused rollout, reduced scope, tight timelines, and success criteria for expansion.\n"
        "- Avoid identical boilerplate; be specific about technical, organizational, or timeline impacts.\n\n"
        "{format_instructions}\n\nProvide only the JSON output."
    )

    prompt = PromptTemplate(
        template=template,
        input_variables=[
            "few_shot",
            "context",
            "module_templates",
            "utility_type",
            "deployment_model",
            "modules",
            "timeline",
            "scope",
            "sections",
            "format_instructions",
        ],
    )

    llm = ChatOpenAI(temperature=0.15, model_name=os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"))
    chain = LLMChain(llm=llm, prompt=prompt)

    format_instructions = parser.get_format_instructions()
    modules_str = ", ".join(request.modules) if request.modules else "[]"

    # Build a compact module_templates string to give the LLM concrete snippets
    module_templates_map = get_module_section_templates(request.modules)
    module_templates_parts: List[str] = []
    for mod in request.modules or []:
        # show only templates relevant to this module
        header = f"Module: {mod}"
        body_parts: List[str] = []
        # find matching key (case-insensitive)
        match_key = None
        for k in MODULE_SECTION_TEMPLATES.keys():
            if k.lower() == (mod or "").lower():
                match_key = k
                break
        if match_key:
            for sec, txt in MODULE_SECTION_TEMPLATES[match_key].items():
                body_parts.append(f"{sec}: {txt}")
        if body_parts:
            module_templates_parts.append(header + "\n" + "\n".join(body_parts))

    module_templates_text = "\n\n".join(module_templates_parts) if module_templates_parts else ""

    logging.info(f"LangChain: calling chain with context_enrichment preview: {context_enrichment[:80]}...")
    try:
        result = chain.run(
            few_shot=few_shot_examples,
            context=context_enrichment,
            module_templates=module_templates_text,
            utility_type=request.utility_type,
            deployment_model=request.deployment_model,
            modules=modules_str,
            timeline=request.timeline,
            scope=request.scope,
            sections=sections_list,
            format_instructions=format_instructions,
        )
        logging.info(f"LangChain: chain returned {len(result)} chars")
    except Exception as e:
        logging.error(f"LangChain chain failed: {e}", exc_info=True)
        raise RuntimeError(f"LLM chain failed: {e}")

    # Parse the JSON output into the Pydantic model
    try:
        parsed = parser.parse(result)

        # Safety: ensure module-specific templates are present — append if the LLM omitted them
        append_map = get_module_section_templates(request.modules)
        for sec, extra in append_map.items():
            if not extra:
                continue
            existing = parsed.section_contents.get(sec, "")
            if extra.strip() not in existing:
                parsed.section_contents[sec] = (existing + "\n\n" + extra).strip()

        return parsed
    except Exception as e:
        raise RuntimeError(f"Failed to parse LLM output into SOWResponse: {e}\nOutput was: {result}")


# ----- Routes -----
@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/generate_sow", response_model=SOWResponse)
def generate_sow(payload: SOWRequest) -> SOWResponse:
    return build_sow(payload)


@app.post("/generate_sow_ai")
def generate_sow_ai(payload: SOWRequest) -> Any:
    """
    AI-powered SOW generation endpoint with fallback chain:
    1. If LANGFLOW_RUN_URL is configured, forward request to Langflow.
    2. Else if OpenAI/LangChain is available, use LangChain to generate AI-powered SOW.
    3. Else fall back to templated local build.

    Configuration (environment variables):
    - LANGFLOW_RUN_URL: optional full URL to POST the flow-run request.
    - LANGFLOW_API_KEY: optional API key for Langflow.
    - OPENAI_API_KEY: required for LangChain fallback.
    """
    run_url = os.getenv("LANGFLOW_RUN_URL")
    api_key = os.getenv("LANGFLOW_API_KEY")

    # Try Langflow first if configured
    if run_url:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            resp = requests.post(run_url, json=payload.dict(), headers=headers, timeout=30)
        except requests.RequestException as e:
            raise HTTPException(status_code=502, detail=f"Error contacting Langflow: {e}")

        if not resp.ok:
            raise HTTPException(status_code=502, detail=f"Langflow returned {resp.status_code}: {resp.text}")

        # Try to parse JSON; if not JSON, return raw text
        try:
            return resp.json()
        except ValueError:
            return {"ai_output": resp.text}

    # Fall back to LangChain/OpenAI if available
    if langchain_available and os.getenv("OPENAI_API_KEY"):
        try:
            return generate_sow_with_langchain(payload)
        except Exception as e:
            logging.warning(f"LangChain generation failed: {e}. Falling back to template.")

    # Final fallback: templated local build
    return build_sow(payload)

