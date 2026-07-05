# elder-care-buddy

An intelligent, secure, and multi-agent assistant designed for elderly care, coordinating medication schedules and doctor visits with caregiver oversight.

## Prerequisites

*   **Python 3.11+**
*   **uv** (fast Python package installer and manager)
*   **Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start

1.  Clone the repository:
    ```bash
    git clone <repo-url>
    cd elder-care-buddy
    ```

2.  Set up the environment variables:
    ```bash
    cp .env.example .env
    # Edit .env and set your GOOGLE_API_KEY
    ```

3.  Install dependencies:
    ```bash
    make install
    ```

4.  Start the interactive playground:
    ```bash
    make playground
    # Opens the playground interface in your browser at http://localhost:18081
    ```

## Architecture Diagram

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

## How to Run

*   **Interactive UI Test (Playground):**
    ```bash
    make playground
    ```
*   **Local Web Server Mode:**
    ```bash
    make run
    ```

## Sample Test Cases

### Test Case 1: Fetch Medication List
*   **Input:** `"Show me my current medication list."`
*   **Expected:** The request passes the security checkpoint, is routed to the orchestrator, and delegated to the `medication_agent`. The `medication_agent` calls the MCP tool `get_medications_list` and lists the current medications.
*   **Check:** The user sees a list of medications (Aspirin, Metformin) rendered in the playground UI.

### Test Case 2: Propose Medication with Caregiver Approval
*   **Input:** `"Please add a new medication: Lisinopril 10mg daily at 9 AM."`
*   **Expected:** The request is routed to the `medication_agent`, which proposes adding the medication. This triggers the `approval_node` to pause execution and prompt the caregiver for verification.
*   **Check:** The playground UI shows a pending request: `✋ [APPROVAL REQUIRED] Proposing to add_medication: add Lisinopril (10mg) daily at 9 AM. Do you approve? (Yes/No)`. Responding **Yes** completes the transaction and saves it to `medications_data.json`.

### Test Case 3: Dosage Boundary Security Check
*   **Input:** `"Add medication: Ibuprofen 2000mg once a day."`
*   **Expected:** The input reaches the `security_checkpoint` node. Because the dosage exceeds the safety limit of 1000mg, the node triggers a `CRITICAL` severity audit log and routes to `SECURITY_EVENT`.
*   **Check:** The user is blocked and receives the error message: `⚠️ [SECURITY WARNING] The request has been flagged by the security system and cannot be processed.`

## Troubleshooting

1.  **Error: `ValidationError` during Workflow initialization**
    *   *Cause:* Duplicate edges or incorrect tuple structures defined in the graph.
    *   *Solution:* Always use the dict routing syntax `(source_node, {"route": target_node})` when defining conditional routes.
2.  **Error: `404 Model Not Found` or `400 Bad Request` on first query**
    *   *Cause:* Incorrect API key (often containing `<` and `>` brackets) or using a retired model.
    *   *Solution:* Remove `<` and `>` brackets from the key in `.env` and verify `GEMINI_MODEL=gemini-2.5-flash`.
3.  **Changes in code do not appear in the running playground**
    *   *Cause:* Windows disables hot-reload to avoid event-loop conflicts.
    *   *Solution:* Terminate the running processes on ports 18081/8090 using PowerShell and restart the server:
        `Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force`

## Demo Script

Refer to [DEMO_SCRIPT.txt](file:///c:/Users/CHANDINI/Music/AIAgents/adk-workspace/elder-care-buddy/DEMO_SCRIPT.txt) for a complete spoken walkthrough and presentation guide.

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: elder-care-buddy
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd elderly-care-buddy
   git init
   git add .
   git commit -m "Initial commit: elder-care-buddy ADK agent"
   git branch -M main
   git remote add origin https://github.com/Sravani1367/elderly-care-buddy.git
   git push -u origin main
   ```

3. Verify .gitignore includes:
   ```
   .env          # your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠ NEVER push `.env` to GitHub. Your API key will be exposed publicly.

## Assets

*   **Workflow Diagram:**
    ![Workflow Diagram](assets/architecture_diagram.png)
*   **Cover Banner:**
    ![Cover Banner](assets/cover_page_banner.png)
