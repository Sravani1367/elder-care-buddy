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

import os
import json
import datetime
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ElderCareMCP")

# Files to store data locally
MEDS_FILE = "medications_data.json"
VISITS_FILE = "appointments_data.json"
ADHERENCE_FILE = "adherence_logs.json"
NOTES_FILE = "doctor_notes.json"

def read_json(filepath, default_value):
    if not os.path.exists(filepath):
        return default_value
    try:
        with open(filepath, "r") as f:
            return json.load(f)
    except Exception:
        return default_value

def write_json(filepath, data):
    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error writing to {filepath}: {e}")

@mcp.tool()
def get_medications_list() -> str:
    """Get the list of currently tracked medications.
    
    Returns:
        A JSON string containing the list of medications.
    """
    meds = read_json(MEDS_FILE, [])
    if not meds:
        # Default mock medications for demonstration if empty
        meds = [
            {"name": "Aspirin", "dosage": "81mg", "schedule": "daily at 8 AM"},
            {"name": "Metformin", "dosage": "500mg", "schedule": "twice daily with meals"}
        ]
        write_json(MEDS_FILE, meds)
    return json.dumps(meds, indent=2)

@mcp.tool()
def get_appointments_list() -> str:
    """Get the list of currently scheduled doctor visits.
    
    Returns:
        A JSON string containing the list of appointments.
    """
    visits = read_json(VISITS_FILE, [])
    if not visits:
        # Default mock doctor visits for demonstration if empty
        visits = [
            {"doctor": "Dr. Smith", "time": "2026-07-10 10:00 AM", "reason": "Cardiology Follow-up"},
            {"doctor": "Dr. Jones", "time": "2026-07-15 02:00 PM", "reason": "Annual Wellness Exam"}
        ]
        write_json(VISITS_FILE, visits)
    return json.dumps(visits, indent=2)

@mcp.tool()
def log_medication_adherence(medication_name: str, taken: bool, timestamp: str) -> str:
    """Log whether the elderly patient took their medication.
    
    Args:
        medication_name: The name of the medication taken.
        taken: True if taken, False otherwise.
        timestamp: The date/time when it was taken or missed (e.g. 2026-07-05 08:00 AM).
        
    Returns:
        A status message.
    """
    logs = read_json(ADHERENCE_FILE, [])
    log_entry = {
        "medication_name": medication_name,
        "taken": taken,
        "timestamp": timestamp,
        "logged_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    logs.append(log_entry)
    write_json(ADHERENCE_FILE, logs)
    status = "taken" if taken else "missed"
    return f"Adherence logged successfully: {medication_name} was marked as {status} at {timestamp}."

@mcp.tool()
def add_doctor_notes(doctor_name: str, notes: str) -> str:
    """Save medical recommendations or notes from a doctor visit.
    
    Args:
        doctor_name: The name of the doctor visited.
        notes: Summary of the visit recommendations/notes.
        
    Returns:
        A status message.
    """
    all_notes = read_json(NOTES_FILE, [])
    note_entry = {
        "doctor_name": doctor_name,
        "notes": notes,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    all_notes.append(note_entry)
    write_json(NOTES_FILE, all_notes)
    return f"Doctor notes saved successfully for {doctor_name}."

if __name__ == "__main__":
    mcp.run()
