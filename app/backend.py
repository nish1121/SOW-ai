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

    template = (
        "You are an assistant that produces a JSON object matching the following Pydantic model. "
        "Ensure the output is valid JSON and matches the model exactly.\n"
        "Model fields: utility_type (str), deployment_model (str), modules (list[str]), timeline (str), "
        "scope (str), sections (list[str]), section_contents (mapping of section title to text).\n\n"
        "Inputs:\nutility_type: {utility_type}\ndeployment_model: {deployment_model}\nmodules: {modules}\n"
        "timeline: {timeline}\nscope: {scope}\n\nSections (expected): {sections}\n\n"
        "{format_instructions}\n\nProvide only the JSON output."
    )

    prompt = PromptTemplate(
        template=template,
        input_variables=["utility_type", "deployment_model", "modules", "timeline", "scope", "sections", "format_instructions"],
    )

    llm = ChatOpenAI(temperature=0.2, model_name=os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"))
    chain = LLMChain(llm=llm, prompt=prompt)

    format_instructions = parser.get_format_instructions()
    modules_str = ", ".join(request.modules) if request.modules else "[]"

    try:
        result = chain.run(
            utility_type=request.utility_type,
            deployment_model=request.deployment_model,
            modules=modules_str,
            timeline=request.timeline,
            scope=request.scope,
            sections=sections_list,
            format_instructions=format_instructions,
        )
    except Exception as e:
        raise RuntimeError(f"LLM chain failed: {e}")

    # Parse the JSON output into the Pydantic model
    try:
        parsed = parser.parse(result)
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
    Proxy endpoint that forwards the SOW request to a Langflow run endpoint.

    Configuration (environment variables):
    - LANGFLOW_RUN_URL: full URL to POST the flow-run request (required to call Langflow).
    - LANGFLOW_API_KEY: optional API key; sent as "Authorization: Bearer <key>".

    If LANGFLOW_RUN_URL is not configured, this endpoint falls back to building
    the SOW locally (same as `/generate_sow`) so the app remains functional
    for local testing.
    """
    run_url = os.getenv("LANGFLOW_RUN_URL")
    api_key = os.getenv("LANGFLOW_API_KEY")

    # If no Langflow configured, return local build for convenience/testing
    if not run_url:
        return build_sow(payload)

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    # Prepare payload to send to Langflow. We'll send the original request as JSON.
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

