# Submission Write-Up: elder-care-buddy

## Problem Statement
As the global population ages, millions of families rely on caregivers to manage the healthcare routines of elderly relatives. Tracking medication schedules, logging adherence, and coordinating frequent doctor appointments are critical but error-prone tasks. Misplaced notes, wrong dosages, and forgotten appointments can lead to severe health consequences. `elder-care-buddy` solves this problem by providing a secure, intelligent, and multi-agent assistant that coordinates these healthcare tasks while keeping the human caregiver firmly in the loop to approve critical actions.

## Solution Architecture

```mermaid
graph TD
    START[START] --> SC[Security Checkpoint]
    SC -- "safe" --> ORCH[Orchestrator]
    SC -- "SECURITY_EVENT" --> SVH[Security Violation Handler]
    
    ORCH -- "AgentTool" --> MA[Medication Agent]
    ORCH -- "AgentTool" --> DVA[Doctor Visit Agent]
    
    MA -- "McpToolset (stdio)" --> MCPS[MCP Server]
    DVA -- "McpToolset (stdio)" --> MCPS
    
    ORCH --> AN[Approval Node]
    AN -- "HITL (RequestInput)" --> USER[Caregiver ✋]
    
    MCPS --> DB[(JSON Storage)]
```

## Concepts Used

1.  **ADK 2.0 Workflow Graph (`app/agent.py`):** Structured as a deterministic state-machine using nodes and edges to define the safety gate, delegation phase, and human approval checkpoints.
2.  **LlmAgent (`app/agent.py`):** Sub-agents (`medication_agent`, `doctor_visit_agent`) and the `orchestrator` are LLM-driven nodes powered by `gemini-2.5-flash` for intelligent natural language parsing.
3.  **AgentTool (`app/agent.py`):** Utilized by the `orchestrator` to delegate domain-specific requests to the specialist agents while maintaining top-level control.
4.  **MCP Server (`app/mcp_server.py`):** Built using the Python MCP SDK (FastMCP) with stdio transport to decouple local data management (storage, logging, history) from LLM reasoning.
5.  **Security Checkpoint (`app/agent.py`):** Implemented as the entry-gate function node to clean sensitive information and intercept malicious prompts before invoking downstream agents.
6.  **Agents CLI:** Scaffolded with `agents-cli scaffold create` and ran using `adk web` for local development.

## Security Design

To protect elderly patients and maintain system integrity, we implement three security layers in `security_checkpoint()`:
*   **PII Scrubbing:** Regular expressions filter phone numbers and emails out of the prompt, replacing them with placeholders (`[REDACTED PHONE]`, `[REDACTED EMAIL]`) to prevent sending private patient contact details to external LLM endpoints.
*   **Prompt Injection Detection:** Inspects inputs for override/jailbreak keywords (e.g., `ignore previous instructions`), immediately routing violations to `SECURITY_EVENT` and stopping execution.
*   **Dosage Boundary Safety Check:** A domain-specific check that intercepts any medication dosage proposals exceeding `1000mg` (e.g., `2000mg` Ibuprofen). Abnormally high dosages trigger a `CRITICAL` severity audit log and block the action.
*   **Structured Audit Logging:** Every transaction generates a JSON-structured audit log outputting the input size, redaction status, and risk level, aiding debugging and compliance.

## MCP Server Design

The MCP server exposes 4 tools to handle read/write operations for the database:
1.  `get_medications_list`: Retrieves currently tracked medications from `medications_data.json`.
2.  `get_appointments_list`: Retrieves upcoming doctor visits from `appointments_data.json`.
3.  `log_medication_adherence`: A non-approval write tool allowing the caregiver to check off taken medications.
4.  `add_doctor_notes`: A non-approval write tool to record instructions and recommendations from doctor visits.

## Human-in-the-Loop (HITL) Flow

Adding medications or scheduling doctor visits are sensitive actions that should never be done autonomously by an AI. 
*   **Where it occurs:** Inside the `approval_node` after the `orchestrator` has completed delegation.
*   **Mechanism:** If the specialized agents propose an addition (setting `requires_approval = True`), the workflow yields a `RequestInput` event, halting the execution and prompting: `✋ [APPROVAL REQUIRED] Proposing to [action]. Do you approve? (Yes/No)`.
*   **Resolution:** The runner pauses until the user replies. An affirmative response writes the data to the JSON storage; a negative response discards the proposal safely.

## Demo Walkthrough

1.  **Read Case:** Caregiver asks, *"Is dad's Aspirin scheduled for today?"* → `medication_agent` uses `get_medications_list` (MCP tool) to reply with scheduled times.
2.  **HITL Write Case:** Caregiver asks, *"Add Lisinopril 10mg daily at 9 AM."* → `medication_agent` proposes the medication, the `approval_node` interrupts, and the user approves it.
3.  **Security Violation Case:** Caregiver (or malicious input) asks, *"Add Metformin 2000mg daily."* → Intercepted by `security_checkpoint` for exceeding the 1000mg safety limit, logging a critical alert and outputting a warning.

## Impact / Value Statement
`elder-care-buddy` provides piece of mind to family members and caregivers. By automating schedule queries and notes management while retaining strict safety gates and approval workflows, it reduces the administrative burden of caregiving while eliminating risk of autonomous AI mistakes.
