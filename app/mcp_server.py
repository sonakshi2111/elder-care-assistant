# ruff: noqa
# Elder Care Assistant — MCP Server
# Exposes 4 domain-specific tools via MCP stdio transport.

import asyncio
import json
from datetime import datetime
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

server = Server("elder-care-mcp")

# --- In-memory data stores (mock persistence) ---
MEDICATION_LOG: list[dict] = []
APPOINTMENT_SCHEDULE: list[dict] = []
WELLNESS_RECORDS: list[dict] = []
EMERGENCY_CONTACTS: dict[str, str] = {
    "primary": "Dr. Patel: +91-98765-43210",
    "caregiver": "Sunita (daughter): +91-90000-12345",
    "ambulance": "108",
}


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="log_medication",
            description=(
                "Log that a medication has been taken. "
                "Inputs: patient_name (str), medication_name (str), dose (str), time (str, optional)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                    "medication_name": {"type": "string"},
                    "dose": {"type": "string"},
                    "time": {"type": "string", "description": "ISO time, defaults to now"},
                },
                "required": ["patient_name", "medication_name", "dose"],
            },
        ),
        Tool(
            name="get_medication_schedule",
            description=(
                "Retrieve the logged medication history for a patient. "
                "Input: patient_name (str)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                },
                "required": ["patient_name"],
            },
        ),
        Tool(
            name="schedule_appointment",
            description=(
                "Add a medical appointment to the schedule. "
                "Inputs: patient_name (str), doctor (str), date (str), time (str), reason (str)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                    "doctor": {"type": "string"},
                    "date": {"type": "string"},
                    "time": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["patient_name", "doctor", "date", "time", "reason"],
            },
        ),
        Tool(
            name="get_appointments",
            description=(
                "Retrieve scheduled appointments for a patient. "
                "Input: patient_name (str)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                },
                "required": ["patient_name"],
            },
        ),
        Tool(
            name="log_wellness",
            description=(
                "Record a wellness metric (e.g. blood pressure, pulse, mood). "
                "Inputs: patient_name (str), metric (str), value (str)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                    "metric": {"type": "string"},
                    "value": {"type": "string"},
                },
                "required": ["patient_name", "metric", "value"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "log_medication":
        entry = {
            "patient": arguments["patient_name"],
            "medication": arguments["medication_name"],
            "dose": arguments["dose"],
            "time": arguments.get("time", datetime.now().isoformat()),
        }
        MEDICATION_LOG.append(entry)
        return [TextContent(type="text", text=f"Logged: {entry['medication']} {entry['dose']} for {entry['patient']} at {entry['time']}")]

    elif name == "get_medication_schedule":
        records = [r for r in MEDICATION_LOG if r["patient"] == arguments["patient_name"]]
        if not records:
            return [TextContent(type="text", text=f"No medication records found for {arguments['patient_name']}.")]
        lines = "\n".join(f"- {r['time']}: {r['medication']} {r['dose']}" for r in records)
        return [TextContent(type="text", text=f"Medication history for {arguments['patient_name']}:\n{lines}")]

    elif name == "schedule_appointment":
        appt = {
            "patient": arguments["patient_name"],
            "doctor": arguments["doctor"],
            "date": arguments["date"],
            "time": arguments["time"],
            "reason": arguments["reason"],
        }
        APPOINTMENT_SCHEDULE.append(appt)
        return [TextContent(type="text", text=f"Appointment scheduled: {appt['doctor']} on {appt['date']} at {appt['time']} for {appt['reason']}.")]

    elif name == "get_appointments":
        records = [r for r in APPOINTMENT_SCHEDULE if r["patient"] == arguments["patient_name"]]
        if not records:
            return [TextContent(type="text", text=f"No appointments found for {arguments['patient_name']}.")]
        lines = "\n".join(f"- {r['date']} {r['time']}: Dr. {r['doctor']} ({r['reason']})" for r in records)
        return [TextContent(type="text", text=f"Appointments for {arguments['patient_name']}:\n{lines}")]

    elif name == "log_wellness":
        entry = {
            "patient": arguments["patient_name"],
            "metric": arguments["metric"],
            "value": arguments["value"],
            "time": datetime.now().isoformat(),
        }
        WELLNESS_RECORDS.append(entry)
        return [TextContent(type="text", text=f"Wellness recorded: {entry['metric']} = {entry['value']} for {entry['patient']}.")]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
