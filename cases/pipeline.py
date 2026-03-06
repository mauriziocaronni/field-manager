"""Adapted WXO pipeline for field-manager.

Processes a single known media file (already in S3) by:
  1. Determining category from MIME type
  2. Calling the appropriate extraction agent (Step 2 of original pipeline)
  3. Calling output_agent to assemble the final result (Step 4)

Skips Step 1 (obj_reader_agent — file already known) and
Step 3 (obj_mover_agent — we keep files in place).
"""

import json
import logging
import re
import time
from datetime import datetime, timezone

from django.conf import settings

logger = logging.getLogger(__name__)

# ── AGENT IDs ─────────────────────────────────────────────────────────────────

AGENT_IDS = {
    "output_agent":                       "bfb56003-e0de-4c31-9243-a6a012bd1b05",
    "video_audio_agent":                  "d910b4de-d44a-43f6-8ae4-5b8e0363dc37",
    "image_description_agent":            "93ed3749-e1c6-4136-98ea-ae8ecd0631b9",
    "doc_spreadsheet_data_unknown_agent": "a8cd334a-8120-493f-a52b-109334c92077",
}

# ── ROUTING ───────────────────────────────────────────────────────────────────

ROUTING = {
    "image":       "image_description_agent",
    "audio":       "video_audio_agent",
    "video":       "video_audio_agent",
    "document":    "doc_spreadsheet_data_unknown_agent",
    "spreadsheet": "doc_spreadsheet_data_unknown_agent",
    "data":        "doc_spreadsheet_data_unknown_agent",
    "archive":     "doc_spreadsheet_data_unknown_agent",
    "code":        "doc_spreadsheet_data_unknown_agent",
    "unknown":     "doc_spreadsheet_data_unknown_agent",
}


# ── HELPERS ───────────────────────────────────────────────────────────────────

def _mime_to_category(mime_type: str) -> str:
    """Map MIME type to pipeline category string."""
    if not mime_type:
        return "unknown"
    mime = mime_type.lower()
    if mime.startswith("image/"):
        return "image"
    if mime.startswith("audio/"):
        return "audio"
    if mime.startswith("video/"):
        return "video"
    if mime in (
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        return "document"
    if mime in (
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "text/csv",
    ):
        return "spreadsheet"
    if mime.startswith("text/"):
        return "document"
    if mime in ("application/zip", "application/x-tar", "application/x-gzip",
                "application/x-bzip2", "application/x-7z-compressed"):
        return "archive"
    return "unknown"


def _call_agent(agent_name: str, message: str) -> str:
    """
    Invoke a WXO agent via the Python SDK (RunClient + ThreadsClient).
    Returns the final assistant message text.

    Requires the ibm-watsonx-orchestrate developer-edition CLI to be active
    in the current environment (orchestrate env activate --type local).
    The SDK reads its configuration (base URL + auth) from the active profile.
    """
    from ibm_watsonx_orchestrate.client.chat.run_client import RunClient
    from ibm_watsonx_orchestrate.client.threads.threads_client import ThreadsClient
    from ibm_watsonx_orchestrate.client.utils import instantiate_client

    logger.info("Calling WXO agent: %s", agent_name)
    agent_id = AGENT_IDS[agent_name]

    run_client = instantiate_client(RunClient)
    threads_client = instantiate_client(ThreadsClient)

    # 1. Create run
    run_resp = run_client.create_run(message=message, agent_id=agent_id)
    run_id = run_resp["run_id"]
    thread_id = run_resp["thread_id"]

    # 2. Wait for completion
    final = run_client.wait_for_run_completion(run_id, poll_interval=2)
    if final.get("status") != "completed":
        raise RuntimeError(
            f"{agent_name} failed (status={final.get('status')}): {final.get('error', '')}"
        )

    # 3. Retrieve thread messages
    thread_resp = threads_client.get_thread_messages(thread_id)
    if isinstance(thread_resp, list):
        messages = thread_resp
    elif isinstance(thread_resp, dict):
        messages = thread_resp.get("data") or thread_resp.get("messages") or []
    else:
        messages = []

    # 4. Extract last assistant message
    for msg in reversed(messages):
        if not isinstance(msg, dict) or msg.get("role") != "assistant":
            continue
        content = msg.get("content", "")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict):
                    if item.get("response_type") == "text":
                        parts.append(item.get("text", ""))
                    elif "text" in item:
                        parts.append(item["text"])
            content = "\n".join(parts)
        logger.info("Agent %s completed (%d chars)", agent_name, len(content))
        return content

    raise RuntimeError(f"{agent_name}: no assistant message in response")


def _extract_json(text: str) -> dict:
    """Extract first JSON block from agent response (```json fenced or raw)."""
    match = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"raw": text}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── PIPELINE ──────────────────────────────────────────────────────────────────

def run_media_pipeline(media) -> dict:
    """
    Run the WXO pipeline for a single known media file.

    Args:
        media: InterventionMedia instance (needs s3_key, mime_type,
               original_filename to be set).

    Returns:
        dict with keys: status, timestamp, timing, file, extraction, output_data
    """
    t_start = time.monotonic()
    bucket = settings.DEFAULT_S3_BUCKET
    key = media.s3_key
    category = _mime_to_category(media.mime_type)
    ext = media.original_filename.rsplit('.', 1)[-1].lower() if '.' in media.original_filename else ''

    logger.info("Pipeline start — key=%s  category=%s", key, category)
    timing = {}

    # ── STEP 2 · EXTRACT CONTENT ──────────────────────────────────────────────
    extraction_agent = ROUTING.get(category, "doc_spreadsheet_data_unknown_agent")
    logger.info("Routing to extraction agent: %s", extraction_agent)

    t0 = time.monotonic()
    extraction_text = _call_agent(
        extraction_agent,
        f"Extract content: key={key}, bucket={bucket}, category={category}, extension={ext}",
    )
    timing["extraction_s"] = round(time.monotonic() - t0, 2)

    extraction_parsed = _extract_json(extraction_text)
    extraction = extraction_parsed.get("extraction", extraction_parsed)

    # ── STEP 4 · OUTPUT AGENT ─────────────────────────────────────────────────
    t0 = time.monotonic()
    output_text = _call_agent(
        "output_agent",
        json.dumps(
            {
                "file": {
                    "key": key,
                    "bucket": bucket,
                    "category": category,
                    "extension": ext,
                    "filename": media.original_filename,
                    "mime_type": media.mime_type,
                },
                "extraction": extraction,
            },
            ensure_ascii=False,
        ),
    )
    timing["output_s"] = round(time.monotonic() - t0, 2)
    output_data = _extract_json(output_text)

    timing["total_s"] = round(time.monotonic() - t_start, 2)

    result = {
        "status": "ok",
        "timestamp": _now_iso(),
        "timing": timing,
        "file": {
            "key": key,
            "bucket": bucket,
            "category": category,
            "extension": ext,
            "filename": media.original_filename,
            "mime_type": media.mime_type,
        },
        "extraction": extraction,
        "output_data": output_data,
    }

    logger.info("Pipeline complete — key=%s  total=%.1fs", key, timing["total_s"])
    return result
