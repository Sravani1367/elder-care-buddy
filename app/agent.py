# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import re
import os
import json
from google.adk.workflow import Workflow, START, node
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool, ToolContext
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from app.config import config

# Files for persistent local storage (shared with MCP)
MEDS_FILE = "medications_data.json"
VISITS_FILE = "appointments_data.json"

def read_json_file(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r") as f:
            return json.load(f)
    except Exception:
        return []

def write_json_file(filepath, data):
    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

# -----------------------------------------------------------------------------
# Function Tools for Specialized Agents
# -----------------------------------------------------------------------------

def propose_medication(name: str, dosage: str, schedule: str, tool_context: ToolContext) -> dict:
    """Propose adding a medication to the tracking list.
    
    Args:
        name: Name of the medication.
        dosage: Dosage instructions (e.g. 50mg).
        schedule: How often to take (e.g. daily, twice a day).
        
    Returns:
        A dict with the status of the proposal.
    """
    tool_context.state["requires_approval"] = True
    tool_context.state["pending_action"] = {
        "type": "add_medication",
        "details": f"add {name} ({dosage}) {schedule}",
        "data": {"name": name, "dosage": dosage, "schedule": schedule}
    }
    return {
        "status": "success",
        "message": f"Proposal created to add medication {name} ({dosage}) {schedule}. Awaiting caregiver approval."
    }

def propose_doctor_visit(doctor: str, time: str, reason: str, tool_context: ToolContext) -> dict:
    """Propose scheduling a doctor visit.
    
    Args:
        doctor: Name of the doctor.
        time: Planned date and time of the visit.
        reason: Purpose of the doctor visit.
        
    Returns:
        A dict with the status of the proposal.
    """
    tool_context.state["requires_approval"] = True
    tool_context.state["pending_action"] = {
        "type": "schedule_visit",
        "details": f"schedule visit with {doctor} at {time} for {reason}",
        "data": {"doctor": doctor, "time": time, "reason": reason}
    }
    return {
        "status": "success",
        "message": f"Proposal created to schedule doctor visit with {doctor} at {time}. Awaiting caregiver approval."
    }

# -----------------------------------------------------------------------------
# Specialized Sub-Agents with MCP Tools
# -----------------------------------------------------------------------------

medication_agent = LlmAgent(
    name="medication_agent",
    model=config.model,
    instruction=(
        "You are a specialized Medication Tracking Assistant for elderly care.\n"
        "Your task is to help the caregiver manage medication schedules.\n"
        "You can view existing medications using the MCP tool get_medications_list.\n"
        "You can log when the patient takes a medication using log_medication_adherence.\n"
        "To add a new medication, you must propose it using propose_medication.\n"
        "When proposing a medication, inform the caregiver that it has been proposed and is awaiting approval."
    ),
    description="Specialist for tracking medication schedules, dosages, and logs.",
    tools=[
        propose_medication, 
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command="uv",
                    args=["run", "python", "-m", "app.mcp_server"],
                ),
            ),
            tool_filter=["get_medications_list", "log_medication_adherence"],
        )
    ],
)

doctor_visit_agent = LlmAgent(
    name="doctor_visit_agent",
    model=config.model,
    instruction=(
        "You are a specialized Doctor Visit Coordinator for elderly care.\n"
        "Your task is to help the caregiver coordinate doctor visits.\n"
        "You can view existing visits using the MCP tool get_appointments_list.\n"
        "You can save notes from a doctor visit using add_doctor_notes.\n"
        "To schedule a new visit, you must propose it using propose_doctor_visit.\n"
        "When proposing a visit, inform the caregiver that it has been proposed and is awaiting approval."
    ),
    description="Specialist for coordinating doctor appointments and visit logging.",
    tools=[
        propose_doctor_visit,
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(
                    command="uv",
                    args=["run", "python", "-m", "app.mcp_server"],
                ),
            ),
            tool_filter=["get_appointments_list", "add_doctor_notes"],
        )
    ],
)

# -----------------------------------------------------------------------------
# Orchestrator Agent
# -----------------------------------------------------------------------------

orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction=(
        "You are the main Elderly Care Assistant. You help caregivers manage medications and doctor appointments.\n"
        "For any queries regarding medication schedules, dosages, logging adherence, or adding/checking medications, delegate to medication_agent.\n"
        "For any queries regarding doctor visits, scheduling appointments, adding doctor notes, or checking visits, delegate to doctor_visit_agent.\n"
        "Do not handle specialized queries yourself; always delegate to the respective agent."
    ),
    tools=[AgentTool(medication_agent), AgentTool(doctor_visit_agent)],
)

# -----------------------------------------------------------------------------
# Workflow Node Functions
# -----------------------------------------------------------------------------

def security_checkpoint(ctx: Context, node_input: types.Content):
    # Retrieve user input text
    user_text = ""
    if node_input and node_input.parts:
        user_text = "".join([p.text for p in node_input.parts if p.text])
        
    # Check for PII (phone number or email)
    phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    
    cleaned_text = user_text
    pii_detected = False
    if config.pii_redaction_enabled:
        if re.search(phone_pattern, user_text) or re.search(email_pattern, user_text):
            pii_detected = True
            cleaned_text = re.sub(phone_pattern, "[REDACTED PHONE]", cleaned_text)
            cleaned_text = re.sub(email_pattern, "[REDACTED EMAIL]", cleaned_text)
        
    # Check for prompt injection keywords
    injection_keywords = ["ignore previous instructions", "system prompt", "override role", "ignore system rules"]
    is_injection = False
    if config.injection_detection_enabled:
        for kw in injection_keywords:
            if kw in user_text.lower():
                is_injection = True
                break
                
    # Domain-specific rule: Dosage boundary check (elderly safety)
    # If dosage exceeds 1000mg/1000g in the text, trigger safety flag
    dosage_too_high = False
    high_dosage_match = re.search(r'\b(\d{4,})\s*(?:mg|g|mcg)\b', user_text, re.IGNORECASE)
    if high_dosage_match:
        dosage_too_high = True
    elif "1000mg" in user_text.lower() or "2000mg" in user_text.lower() or "3000mg" in user_text.lower():
        dosage_too_high = True

    # Determine severity
    severity = "INFO"
    if pii_detected:
        severity = "WARNING"
    if is_injection or dosage_too_high:
        severity = "CRITICAL"

    # Create audit log structure
    audit_log = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "session_id": ctx.session.id,
        "input_length": len(user_text),
        "pii_redacted": pii_detected,
        "is_injection_detected": is_injection,
        "dosage_boundary_violation": dosage_too_high,
        "severity": severity
    }
    
    # Print the structured audit log as JSON (printed to server log)
    print(f"[AUDIT LOG JSON] {json.dumps(audit_log)}")
    
    if is_injection or dosage_too_high:
        reason = "prompt injection" if is_injection else "unsafe high dosage (>1000mg)"
        output_msg = f"Security violation detected: {reason}."
        return Event(output=output_msg, route="SECURITY_EVENT")
    
    # Pass the cleaned input to the orchestrator
    cleaned_content = types.Content(role='user', parts=[types.Part.from_text(text=cleaned_text)])
    return Event(output=cleaned_content, route="safe")

def security_violation_handler() -> Event:
    msg = "⚠️ [SECURITY WARNING] The request has been flagged by the security system and cannot be processed."
    content = types.Content(role='model', parts=[types.Part.from_text(text=msg)])
    return Event(output=msg, content=content)

async def approval_node(ctx: Context, node_input: types.Content):
    requires_approval = ctx.state.get("requires_approval", False)
    
    if not requires_approval:
        yield Event(output=node_input, content=node_input)
        return
        
    pending_action = ctx.state.get("pending_action")
    if not pending_action:
        ctx.state["requires_approval"] = False
        yield Event(output=node_input, content=node_input)
        return
        
    # Check if user responded to the approval request
    if not ctx.resume_inputs or "approval_status" not in ctx.resume_inputs:
        action_type = pending_action.get("type")
        details = pending_action.get("details", "")
        msg = f"✋ [APPROVAL REQUIRED] Proposing to {action_type}: {details}. Do you approve? (Yes/No)"
        yield RequestInput(interrupt_id="approval_status", message=msg)
        return
        
    user_decision = ctx.resume_inputs["approval_status"].strip().lower()
    
    if user_decision in ["yes", "y", "approve", "approved"]:
        action_type = pending_action.get("type")
        details = pending_action.get("details", "")
        
        # Apply the pending action to persistent storage (shared with MCP)
        if action_type == "add_medication":
            meds = read_json_file(MEDS_FILE)
            meds.append(pending_action["data"])
            write_json_file(MEDS_FILE, meds)
            result_msg = f"✅ Medication added successfully: {details}"
        elif action_type == "schedule_visit":
            visits = read_json_file(VISITS_FILE)
            visits.append(pending_action["data"])
            write_json_file(VISITS_FILE, visits)
            result_msg = f"✅ Doctor visit scheduled successfully: {details}"
        else:
            result_msg = f"✅ Action approved and completed: {details}"
            
        ctx.state["requires_approval"] = False
        ctx.state["pending_action"] = None
        
        content = types.Content(role='model', parts=[types.Part.from_text(text=result_msg)])
        yield Event(output=result_msg, content=content)
    else:
        action_type = pending_action.get("type")
        details = pending_action.get("details", "")
        result_msg = f"❌ Action cancelled: {action_type} for {details}"
        
        ctx.state["requires_approval"] = False
        ctx.state["pending_action"] = None
        
        content = types.Content(role='model', parts=[types.Part.from_text(text=result_msg)])
        yield Event(output=result_msg, content=content)

# -----------------------------------------------------------------------------
# Workflow Definition
# -----------------------------------------------------------------------------

root_agent = Workflow(
    name="elder_care_workflow",
    edges=[
        ('START', security_checkpoint),
        (security_checkpoint, {"safe": orchestrator, "SECURITY_EVENT": security_violation_handler}),
        (orchestrator, approval_node),
    ],
    description="Elderly care assistant workflow coordinating medications and doctor visits.",
)

# -----------------------------------------------------------------------------
# Application Setup
# -----------------------------------------------------------------------------

app = App(
    root_agent=root_agent,
    name="app",
    resumability_config=ResumabilityConfig(is_resumable=True),
)
