import streamlit as st
import os
import requests

# ---------- Constants / Config ----------
UTILITY_TYPES = ["Electric", "Water", "Multi-Service"]
DEPLOYMENT_MODELS = ["Cloud", "OnPrem"]
MODULE_OPTIONS = ["CIS", "ERP", "WMS", "HCM"]

DEFAULT_TIMELINE = "12 months implementation + 3 months post-go-live support"

SOW_SECTIONS = [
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

# ---------- Helper Functions ----------
def generate_sow_markdown(
    utility_type: str,
    deployment_model: str,
    modules: list[str],
    timeline: str,
    scope: str,
) -> str:
    """Generate a basic SOW markdown block."""
    modules_str = ", ".join(modules) if modules else "None selected"

    header_block = f"""
**Utility Type:** {utility_type}  
**Deployment Model:** {deployment_model}  
**Modules Selected:** {modules_str}  
**Timeline:** {timeline}  
**Scope Details:** {scope or "N/A"}
"""

    sections_block = "\n".join([f"- **{section}**" for section in SOW_SECTIONS])

    return header_block + "\n---\n\n" + sections_block


def main() -> None:
    st.title("Utility SOW Generator")

    # ---------- Inputs ----------
    utility_type = st.selectbox("Select Utility Type", UTILITY_TYPES)

    deployment_model = st.radio("Deployment Model", DEPLOYMENT_MODELS, horizontal=True)

    modules = st.multiselect("Select Modules", MODULE_OPTIONS)

    timeline = st.text_input(
        "Enter Timeline Details",
        value=DEFAULT_TIMELINE,
        help="Example: 12 months implementation + 3 months post-go-live support",
    )

    scope = st.text_area(
        "Enter Scope Details or Preferences",
        placeholder="Describe scope, constraints, integration needs, etc.",
    )

    # ---------- Generate SOW ----------
    if st.button("Generate SOW"):
        if not timeline.strip():
            st.warning("Please provide a valid timeline before generating the SOW.")
            return

        st.subheader("Structured SOW Draft")

        # Try calling backend AI proxy endpoint. If LANGFLOW is not configured,
        # the backend will fall back to a local builder.
        backend_url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
        ai_endpoint = f"{backend_url.rstrip('/')}/generate_sow_ai"

        payload = {
            "utility_type": utility_type,
            "deployment_model": deployment_model,
            "modules": modules,
            "timeline": timeline,
            "scope": scope,
        }

        try:
            resp = requests.post(ai_endpoint, json=payload, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            # If backend returned the structured SOWResponse, render it.
            if all(k in data for k in ("utility_type", "deployment_model", "timeline", "scope", "sections")):
                modules_str = ", ".join(data.get("modules", [])) or "None selected"
                header_block = f"""
**Utility Type:** {data.get('utility_type')}  
**Deployment Model:** {data.get('deployment_model')}  
**Modules Selected:** {modules_str}  
**Timeline:** {data.get('timeline')}  
**Scope Details:** {data.get('scope') or 'N/A'}
"""
                st.markdown(header_block + "\n---\n\n")

                # If detailed section contents are provided, render each section with its content.
                section_contents = data.get("section_contents") or {}
                if section_contents:
                    for s in data.get("sections", []):
                        # Some sources may include newline characters in section names; normalize
                        sec_name = s.strip()
                        st.markdown(f"### {sec_name}")
                        st.markdown(section_contents.get(sec_name, "*Content not available.*"))
                else:
                    # Fallback: render the list of section headings
                    sections_block = "\n".join([f"- **{s}**" for s in data.get("sections", [])])
                    st.markdown(sections_block)
            else:
                # Otherwise pretty-print whatever the AI returned
                st.json(data)

        except requests.RequestException as e:
            st.error(f"Failed to call backend AI endpoint: {e}. Falling back to local SOW generator.")
            sow_md = generate_sow_markdown(
                utility_type=utility_type,
                deployment_model=deployment_model,
                modules=modules,
                timeline=timeline,
                scope=scope,
            )
            st.markdown(sow_md)


if __name__ == "__main__":
    main()
