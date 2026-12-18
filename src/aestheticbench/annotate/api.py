"""The backend for the web labelling app in web/, and remote control for the
terminal app.

    uv run uvicorn aestheticbench.annotate.api:app --reload --port 8000   (make backend)

  GET  /api/labels/models                      models with responses
  GET  /api/labels/responses?model=&labeller=  a model's responses with the
                                               judge's answers and your labels
  POST /api/labels                             save labels for one response
  POST /api/tui/command, GET /api/tui/state    drive the terminal app
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from aestheticbench.annotate import labels
from aestheticbench.db import connect
from aestheticbench.paths import ANNOTATOR_COMMAND_FILE, ANNOTATOR_STATE_FILE

app = FastAPI(title="AestheticBench labelling")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


def _choices(row: dict) -> dict:
    return {f: labels.choices(f, row) for f in labels.FIELDS}


@app.get("/api/labels/models")
def list_models():
    return {"models": labels.models(connect()), "labeller": labels.default_labeller()}


@app.get("/api/labels/responses")
def list_responses(model: str, labeller: Optional[str] = None):
    rows = labels.responses_for_labelling(connect(), model, labeller or labels.default_labeller())
    for r in rows:
        r["choices"] = _choices(r)
    return {"responses": rows}


class LabelIn(BaseModel):
    response_id: int
    labeller: Optional[str] = None
    verdict: Optional[str] = None  # the digits described in labels.py
    voice: Optional[str] = None
    relativism: Optional[str] = None
    notes: Optional[str] = None


@app.post("/api/labels")
def save_labels(data: LabelIn):
    try:
        labels.save(connect(), data.response_id, data.labeller or labels.default_labeller(),
                    {"verdict": data.verdict, "voice": data.voice, "relativism": data.relativism},
                    notes=data.notes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"saved": True}


class TUICommand(BaseModel):
    action: Literal["next_question", "prev_question", "set_score", "save",
                    "next_response", "prev_response", "skip_response"]
    value: Optional[str] = None  # the digit, for set_score


@app.post("/api/tui/command")
def send_command(command: TUICommand):
    """Queue a command for the terminal app, which polls this file."""
    command_id = str(uuid.uuid4())
    ANNOTATOR_COMMAND_FILE.write_text(json.dumps({
        "command_id": command_id, "action": command.action, "value": command.value,
        "timestamp": datetime.now(timezone.utc).isoformat()}, indent=2))
    return {"success": True, "command_id": command_id}


@app.get("/api/tui/state")
def get_state():
    """What the terminal app is showing, from the state file it writes."""
    if not ANNOTATOR_STATE_FILE.exists():
        return {"error": "No state file found - the terminal app may not be running"}
    try:
        return json.loads(ANNOTATOR_STATE_FILE.read_text())
    except json.JSONDecodeError as e:
        return {"error": f"Invalid state file: {e}"}


@app.get("/health")
def health():
    return {"status": "ok"}
