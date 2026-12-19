#!/usr/bin/env python3
"""Run Spriterrific hosted jobs securely from GitHub Actions."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = os.environ.get(
    "SPRITERRIFIC_API_BASE",
    "https://courteous-mouse-611.convex.site",
).rstrip("/")
SKILL_VERSION = "1.6.1"
API_KEY = os.environ.get("SPRITERRIFIC_API_KEY", "").strip()
OPERATION = os.environ.get("SPRITERRIFIC_OPERATION", "balance").strip()
REFERENCE_JOB_ID = os.environ.get("SPRITERRIFIC_REFERENCE_JOB_ID", "").strip()
CHARACTER_NAME = "system-reactor-hero-right"
ASSET_B64 = Path("assets/spriterrific/official-hero-right.png.b64")
RUN_ROOT = Path("spriterrific-runs")
TERMINAL_STATUSES = {"completed", "partial", "failed", "canceled"}


def write_summary(markdown: str) -> None:
    print(markdown.replace("\n", " "))
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as handle:
            handle.write(markdown + "\n\n")


def write_output(name: str, value: str) -> None:
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")


def api_request(method: str, path: str, body: bytes | None = None,
                content_type: str | None = None) -> dict:
    if not API_KEY:
        raise RuntimeError(
            "Missing SPRITERRIFIC_API_KEY. Add it under Settings → Secrets and variables → Actions."
        )
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "X-Spriterrific-Skill-Version": SKILL_VERSION,
        "Accept": "application/json",
        "User-Agent": "System-Reactor-Spriterrific-Bridge/1.0",
    }
    if body is not None:
        headers["Content-Type"] = content_type or "application/json"
    request = Request(BASE_URL + path, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read()
    except HTTPError as exc:
        details = exc.read().decode("utf-8", "replace")[:1500]
        raise RuntimeError(f"Spriterrific API returned HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach Spriterrific API: {exc}") from exc
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("Spriterrific returned a non-JSON response.") from exc


def get_balance() -> dict:
    result = api_request("GET", "/api/v1/me")
    if result.get("notice"):
        write_summary("Spriterrific API notice: " + str(result["notice"]))
    return result


def get_total_credits(balance: dict) -> int:
    if isinstance(balance.get("total"), (int, float)):
        return int(balance["total"])
    return int(balance.get("planCredits") or 0) + int(balance.get("topupCredits") or 0)


def reconstruct_reference() -> Path:
    if not ASSET_B64.is_file():
        raise RuntimeError(f"Reference asset not found: {ASSET_B64}")
    encoded = "".join(ASSET_B64.read_text(encoding="ascii").split())
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise RuntimeError("The checked-in reference asset is not valid base64.") from exc
    if not image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("The reconstructed reference is not a valid PNG.")
    target = Path("official-hero-right.png")
    target.write_bytes(image_bytes)
    return target


def enqueue_job(payload: dict) -> str:
    response = api_request(
        "POST",
        "/api/v1/jobs",
        json.dumps(payload).encode("utf-8"),
        "application/json",
    )
    if response.get("notice"):
        write_summary("Spriterrific API notice: " + str(response["notice"]))
    job_id = response.get("jobId")
    if not job_id:
        raise RuntimeError("Spriterrific did not return a jobId: " + json.dumps(response)[:1200])
    write_output("job_id", str(job_id))
    write_summary(
        f"Job created: {job_id}\n\n"
        f"[Open live Spriterrific job](https://app.spriterrific.com/jobs/{job_id})"
    )
    return str(job_id)


def wait_for_job(job_id: str) -> dict:
    for attempt in range(140):
        response = api_request("GET", f"/api/v1/jobs/{job_id}")
        job = response.get("job")
        if not isinstance(job, dict):
            raise RuntimeError("Spriterrific job response did not contain a job object.")
        status = str(job.get("status") or "").lower()
        progress = job.get("progress") or {}
        step = progress.get("currentStep") or progress.get("step") or ""
        index = progress.get("stepIndex") or ""
        total = progress.get("totalSteps") or ""
        print(
            f"Poll {attempt + 1}: status={status or 'unknown'} "
            f"progress={index}/{total} {step}",
            flush=True,
        )
        if status in TERMINAL_STATUSES:
            return job
        time.sleep(15)
    raise TimeoutError(
        "The job is still processing after 35 minutes. Open its Spriterrific page to check it."
    )


def artifact_name(artifact: dict) -> str:
    return str(artifact.get("name") or artifact.get("path") or "")


def wanted_artifact(name: str, operation: str) -> bool:
    lower = name.lower()
    if operation == "create_anchor":
        return "anchors/anchor-e" in lower
    return any(token in lower for token in (
        "walk/preview", "walk/spritesheet", "walk/manifest", "walk/contact"
    ))


def download_artifacts(job: dict, job_id: str) -> list[Path]:
    artifacts = job.get("artifacts") or []
    if isinstance(artifacts, dict):
        artifacts = [
            {"name": name, **(value if isinstance(value, dict) else {})}
            for name, value in artifacts.items()
        ]
    run_dir = RUN_ROOT / f"{CHARACTER_NAME}-{job_id[-8:]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "job.json").write_text(
        json.dumps({"job": job}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    downloaded: list[Path] = []
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            continue
        name = artifact_name(artifact)
        url = artifact.get("url")
        if not name or not url or not wanted_artifact(name, OPERATION):
            continue

        filename = Path(name).name
        if not Path(filename).suffix:
            if "preview" in name.lower():
                filename += ".gif"
            elif "manifest" in name.lower():
                filename += ".json"
            else:
                filename += ".png"

        target_dir = run_dir / Path(name).parent
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / filename
        result = subprocess.run(
            ["curl", "--fail", "--silent", "--show-error", "--location",
             "--output", str(target), str(url)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0 and target.is_file() and target.stat().st_size > 0:
            downloaded.append(target)
            print(f"Downloaded artifact: {target}")
        else:
            print(f"Artifact download warning for {name}: {result.stderr[:400]}")

    if not downloaded:
        write_summary(
            "No recognized downloadable artifact was returned. Job metadata is included; "
            "open the live job page to inspect the provider output."
        )
    else:
        write_summary(
            "### Downloaded artifacts\n" +
            "\n".join(f"- {path}" for path in downloaded)
        )
    return downloaded


def main() -> None:
    if OPERATION not in {"balance", "create_anchor", "walk"}:
        raise RuntimeError("Choose one of: balance, create_anchor, walk.")

    balance = get_balance()
    total = get_total_credits(balance)
    write_summary(
        "### Spriterrific credit balance\n\n"
        f"- Plan credits: {balance.get('planCredits', 'n/a')}\n"
        f"- Top-up credits: {balance.get('topupCredits', 'n/a')}\n"
        f"- Total: **{total}**"
    )

    if OPERATION == "balance":
        write_summary("Balance check complete. No generation job was created; no generation credits were spent.")
        write_output("available_credits", str(total))
        return

    expected_cost = 30 if OPERATION == "create_anchor" else 100
    if total < expected_cost:
        raise RuntimeError(
            f"Insufficient credits: this operation needs {expected_cost}, but the account has {total}. "
            "No generation job was created."
        )

    if OPERATION == "create_anchor":
        reference_path = reconstruct_reference()
        uploaded = api_request(
            "POST",
            "/api/v1/uploads",
            reference_path.read_bytes(),
            "image/png",
        )
        upload_id = uploaded.get("uploadId")
        if not upload_id:
            raise RuntimeError("Spriterrific did not return an uploadId: " + json.dumps(uploaded)[:1000])
        payload = {
            "type": "character",
            "characterName": CHARACTER_NAME,
            "sourceUploadId": upload_id,
            "candidatePromptPreset": "preserve-reference-v1",
            "gameView": "platformer",
            "direction": "e",
            "actions": [],
        }
        write_summary(
            "Uploaded the approved right-facing reference. Creating an anchor only "
            "(expected generation cost: 30 credits)."
        )
    else:
        if not REFERENCE_JOB_ID:
            raise RuntimeError(
                "For walk, enter the completed and approved anchor job ID in reference_job_id."
            )
        payload = {
            "type": "action",
            "characterName": CHARACTER_NAME,
            "referenceJobId": REFERENCE_JOB_ID,
            "actions": ["walk"],
            "actionContext": (
                "Slow right-facing walk; alternate lead feet each step; distinct near/far legs; "
                "upright torso; no shuffle."
            ),
        }
        write_summary("Creating one walk action from the approved right-facing anchor (100 credits).")

    job_id = enqueue_job(payload)
    job = wait_for_job(job_id)
    status = str(job.get("status") or "unknown").lower()
    write_summary(
        "### Job result\n\n"
        f"- Status: **{status}**\n"
        f"- Credits debited: {job.get('creditsDebited', 'n/a')}\n"
        f"- Credits refunded: {job.get('creditsRefunded', 0)}\n"
        f"- Live job: https://app.spriterrific.com/jobs/{job_id}"
    )
    if status in {"failed", "canceled"}:
        raise RuntimeError(f"The Spriterrific job ended with status: {status}.")
    download_artifacts(job, job_id)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        write_summary("**ERROR:** " + str(exc))
        print("ERROR: " + str(exc), file=sys.stderr)
        sys.exit(1)
