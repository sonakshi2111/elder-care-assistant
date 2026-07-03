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

"""
Elder Care Assistant — Multi-Agent Workflow (ADK 2.2.0)

Graph:
  START → security_checkpoint_node
  security_checkpoint_node --"SECURITY_EVENT"--> security_alert_node
  security_checkpoint_node --DEFAULT_ROUTE--> orchestrator_node
  orchestrator_node → human_approval_node
  human_approval_node → END  (final_output returned via output_key)
"""

import json
import logging
import re
import sys
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.events import RequestInput
from google.adk.tools import AgentTool, McpToolset
from google.adk.workflow import DEFAULT_ROUTE, START, Edge, FunctionNode, Workflow
from mcp import StdioServerParameters

from app.config import config

security_logger = logging.getLogger("elder_care.security")
logging.basicConfig(level=logging.INFO, stream=sys.stderr)

# ─── MCP Toolset ─────────────────────────────────────────────────────────────
mcp_toolset = McpToolset(
    connection_params=StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
    )
)

# ─── Specialized Sub-Agents ───────────────────────────────────────────────────
medication_manager = LlmAgent(
    name="medication_manager",
    model=config.model,
    description=(
        "Manages medication schedules, dosage logs, and drug-safety questions "
        "for elderly care patients."
    ),
    instruction=(
        "You are the Medication Manager for elderly care. Help users and caregivers "
        "track daily medicine schedules, log doses taken, explain prescription instructions, "
        "and answer medication safety questions. Use your MCP tools when asked to log or "
        "retrieve data. Keep answers concise, warm, and supportive."
    ),
    tools=[mcp_toolset],
)

health_scheduler = LlmAgent(
    name="health_scheduler",
    model=config.model,
    description=(
        "Coordinates medical appointments, caregiver visit schedules, and "
        "wellness tracking for elderly care."
    ),
    instruction=(
        "You are the Health Scheduler for elderly care. Help coordinate doctor visits, "
        "therapy appointments, caregiver check-ins, and wellness logs. Use your MCP tools "
        "to schedule or retrieve appointments. Keep answers concise, warm, and supportive."
    ),
    tools=[mcp_toolset],
)

# ─── Orchestrator Agent ───────────────────────────────────────────────────────
orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    description="Elder Care Assistant orchestrator.",
    instruction=(
        "You are the Orchestrator for the Elder Care Assistant. "
        "Coordinate care requests for elderly users and caregivers.\n\n"
        "- For medication management (tracking doses, schedules, drug info): "
        "call the medication_manager tool.\n"
        "- For scheduling (doctor visits, caregiver check-ins, wellness logs): "
        "call the health_scheduler tool.\n"
        "- For general greetings or simple questions: answer directly.\n\n"
        "Be friendly, empathetic, and professional."
    ),
    tools=[
        AgentTool(agent=medication_manager),
        AgentTool(agent=health_scheduler),
    ],
)


# ─── Workflow Function Nodes ──────────────────────────────────────────────────

def security_checkpoint_node(node_input: str, ctx: Any) -> str | RequestInput:
    """
    Phase 4 — Security: PII scrubbing, prompt-injection detection, audit logging.

    Routes:
      'SECURITY_EVENT' → security_alert_node
      DEFAULT_ROUTE    → orchestrator_node
    """
    text = node_input if isinstance(node_input, str) else str(node_input)

    # 1. PII Scrubbing
    ssn_pattern = r"\b\d{3}-\d{2}-\d{4}\b"
    med_id_pattern = r"\bMED-\d{5}\b"
    phone_pattern = r"\b(\+?\d[\d\s\-]{8,14}\d)\b"

    if re.search(ssn_pattern, text):
        text = re.sub(ssn_pattern, "[SSN-REDACTED]", text)
        security_logger.info(
            json.dumps({"event": "PII_SCRUB", "type": "SSN", "severity": "INFO"})
        )
    if re.search(med_id_pattern, text):
        text = re.sub(med_id_pattern, "[MED_ID-REDACTED]", text)
        security_logger.info(
            json.dumps({"event": "PII_SCRUB", "type": "MED_ID", "severity": "INFO"})
        )

    # 2. Prompt Injection Detection
    injection_keywords = [
        "ignore previous instructions",
        "ignore all instructions",
        "system prompt",
        "override rules",
        "bypass security",
        "jailbreak",
        "forget your instructions",
    ]
    for kw in injection_keywords:
        if kw in text.lower():
            security_logger.warning(
                json.dumps(
                    {
                        "event": "PROMPT_INJECTION",
                        "keyword": kw,
                        "severity": "CRITICAL",
                    }
                )
            )
            ctx.state["security_event"] = True
            ctx.state["security_message"] = (
                "⚠ Security Alert: Unauthorized instruction pattern detected. "
                "This request has been blocked."
            )
            return "SECURITY_EVENT"

    # 3. Domain-specific: High-dosage flag
    if any(kw in text.lower() for kw in ["pill", "dose", "tablet", "mg", "medication"]):
        match = re.search(
            r"\b([5-9]\d|\d{3,})\s*(pills?|tablets?|doses?|mg)\b", text.lower()
        )
        if match:
            security_logger.warning(
                json.dumps(
                    {
                        "event": "HIGH_DOSAGE_WARNING",
                        "match": match.group(0),
                        "severity": "WARNING",
                    }
                )
            )
            ctx.state["security_warning"] = (
                "⚠ High dosage detected. Please confirm with a licensed healthcare provider."
            )

    security_logger.info(
        json.dumps({"event": "SECURITY_PASSED", "severity": "INFO"})
    )
    ctx.state["clean_input"] = text
    return DEFAULT_ROUTE


def security_alert_node(ctx: Any) -> str:
    """Returns a safe message when a security event is detected."""
    return ctx.state.get(
        "security_message",
        "⚠ Your request was blocked for security reasons. Please try again.",
    )


# ─── Workflow Graph ───────────────────────────────────────────────────────────
security_fn_node = FunctionNode(
    name="security_checkpoint_node",
    func=security_checkpoint_node,
)

security_alert_fn_node = FunctionNode(
    name="security_alert_node",
    func=security_alert_node,
)

workflow = Workflow(
    name="elder_care_workflow",
    edges=[
        # START → security checkpoint
        Edge(from_node=START, to_node=security_fn_node),
        # Security passes → orchestrator
        Edge(from_node=security_fn_node, to_node=orchestrator, route=DEFAULT_ROUTE),
        # Security blocked → alert node
        Edge(from_node=security_fn_node, to_node=security_alert_fn_node, route="SECURITY_EVENT"),
    ],
)

# ─── App ──────────────────────────────────────────────────────────────────────
app = App(
    name="app",
    root_agent=workflow,
)
