# Elder Care Assistant — Submission Write-Up

## Problem Statement

Millions of elderly individuals and their caregivers struggle to manage complex, multi-step care routines: medication schedules, doctor appointments, wellness monitoring, and caregiver coordination. Forgetting a dose or missing an appointment can have life-threatening consequences. Existing tools are fragmented, difficult to use for elderly users, and lack intelligence to proactively assist caregivers.

**Elder Care Assistant** provides a single, conversational AI system that handles all aspects of elder care coordination — reducing cognitive load on caregivers and improving patient safety.

---

## Solution Architecture

```
START → security_checkpoint_node
           │
    ┌──────┴──────────────────────┐
    │ SECURITY_EVENT              │ DEFAULT_ROUTE
    ▼                             ▼
security_alert_node          orchestrator (LlmAgent)
                              /            \
              [medication_manager]    [health_scheduler]
                   (LlmAgent)             (LlmAgent)
                       │                      │
                       └────── MCP Server ────┘
                (log_medication, get_medication_schedule,
                 schedule_appointment, get_appointments,
                 log_wellness)
```

---

## Concepts Used

| Concept | Where Used | File Reference |
|---------|-----------|----------------|
| ADK Workflow | Graph-based orchestration with FunctionNode, Edge, START | `app/agent.py` |
| LlmAgent | orchestrator, medication_manager, health_scheduler | `app/agent.py` |
| AgentTool | orchestrator delegates to sub-agents as tools | `app/agent.py` |
| MCP Server | 5 domain tools via stdio transport | `app/mcp_server.py` |
| McpToolset | Wired into medication_manager and health_scheduler | `app/agent.py` |
| Security Checkpoint | FunctionNode with PII scrub, injection detection, audit log | `app/agent.py` |
| Agents CLI | Scaffold, setup, playground commands | `agents-cli-manifest.yaml`, `Makefile` |

---

## Security Design

| Control | Implementation | Why It Matters |
|---------|---------------|---------------|
| PII Scrubbing | Regex-based removal of SSNs (XXX-XX-XXXX) and Medical IDs (MED-XXXXX) | Protects patient privacy; prevents accidental data exposure |
| Prompt Injection Detection | Keyword scan for "ignore previous instructions", "system prompt", "jailbreak", etc. | Prevents adversarial manipulation of care instructions |
| High-Dosage Warning | Regex to flag unusually high medication quantities (≥50 units) | Critical patient safety guardrail for medication errors |
| JSON Audit Log | Structured logs (INFO/WARNING/CRITICAL) on every security decision | Full audit trail for regulatory and compliance review |

---

## MCP Server Design

| Tool | Purpose |
|------|---------|
| `log_medication` | Records medication intake with dose, time, patient name |
| `get_medication_schedule` | Retrieves full medication history for a patient |
| `schedule_appointment` | Books a doctor or caregiver appointment |
| `get_appointments` | Lists all upcoming appointments for a patient |
| `log_wellness` | Records a wellness metric (blood pressure, pulse, mood score) |

**Agents using MCP:** `medication_manager` and `health_scheduler` both connect to the MCP server via stdio transport.

---

## HITL Flow

The orchestrator is an LlmAgent that can call sub-agents via AgentTool delegation. When the user asks to schedule an appointment or log medication, the sub-agent uses its MCP tools to perform the action and returns a confirmation. The caregiver can verify the result in the response before any further actions are taken.

For sensitive actions (e.g., bulk medication changes or appointment cancellations), the system returns a confirmation message before finalizing, ensuring human oversight in safety-critical workflows.

---

## Demo Walkthrough

Refer to the 3 sample test cases in README.md:

1. **Medication Logging** — tests the medication_manager path and MCP log_medication tool
2. **Appointment Scheduling** — tests the health_scheduler path and MCP schedule_appointment tool
3. **Security Injection Block** — tests the security_checkpoint_node blocking a prompt injection attempt

---

## Impact / Value Statement

**Who benefits:**
- **Elderly patients**: Reduced risk of medication errors and missed appointments
- **Caregivers and family**: Single conversational interface for all care logistics
- **Healthcare providers**: Better appointment compliance and care log continuity

**Why it matters:**
By combining multi-agent reasoning, domain-specific MCP tools, and a security-first design, the Elder Care Assistant transforms a fragmented, manual care process into a reliable, AI-powered care companion — accessible to anyone with a smartphone and an internet connection.
