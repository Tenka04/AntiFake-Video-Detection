import logging
import os
import sys

# Ensure the proto models are available for local gRPC development
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../model/proto')))

try:
    import grpc
    import video_detector_pb2
    import video_detector_pb2_grpc
except ImportError:
    logging.warning("gRPC proto files not found. gRPC mode unavailable.")
    grpc = None
    video_detector_pb2, video_detector_pb2_grpc = None, None


def analyze_video(video_path: str, job_id: str):
    """
    Route analysis to the ML inference server.

    - Production (MODEL_SERVICE_HOST starts with http): Uses gradio_client
      to call the HF Spaces Gradio app, which is free-tier compatible.
    - Local development: Uses gRPC on the raw host:port.
    """
    host = os.environ.get('MODEL_SERVICE_HOST', 'localhost:50051')

    # ── Gradio / HTTP mode (production — Hugging Face Spaces) ─────────
    if host.startswith("http"):
        return _analyze_via_gradio(host, video_path, job_id)

    # ── gRPC mode (local development / Docker Compose) ────────────────
    return _analyze_via_grpc(host, video_path, job_id)


def _normalize_result(raw: dict, job_id: str) -> dict:
    """Normalize poc_runtime/Gradio dict schema and gRPC list schema into one canonical response."""
    if not isinstance(raw, dict):
        return {"error": f"Unexpected response type: {type(raw).__name__}"}
    if "error" in raw and raw["error"]:
        return {"error": str(raw["error"])}

    summary = raw.get("summary")
    if isinstance(summary, str) and summary.startswith("Analysis failed:") and not raw.get("detectors"):
        return {"error": summary}

    if "ai_probability" in raw:
        ai_probability = float(raw["ai_probability"])
    elif "score" in raw:
        ai_probability = float(raw["score"])
    else:
        return {"error": "Model response missing ai_probability/score"}

    if "confidence" not in raw:
        return {"error": "Model response missing confidence"}
    confidence = float(raw["confidence"])

    raw_detectors = raw.get("detectors")
    detectors_list = []
    if isinstance(raw_detectors, dict):
        for key, item in raw_detectors.items():
            details = item.get("details", {}) if isinstance(item, dict) else {}
            detectors_list.append(
                {
                    "name": str(key).upper(),
                    "ai_score": float(item["score"]),
                    "confidence": float(item["confidence"]),
                    "reason": str(details.get("reason", "")),
                }
            )
    elif isinstance(raw_detectors, list):
        detectors_list = raw_detectors

    return {
        "job_id": raw.get("job_id", job_id),
        "ai_probability": ai_probability,
        "confidence": confidence,
        "summary": summary or "Analysis complete.",
        "detectors": detectors_list,
    }


def _analyze_via_gradio(space_url: str, video_path: str, job_id: str):
    """
    Call the Gradio-based ML server on Hugging Face Spaces.

    The Gradio app exposes an API at /api/predict that accepts a video file
    and returns the forensic analysis results as JSON.
    """
    try:
        from gradio_client import Client, handle_file

        logging.info(f"[Gradio] Connecting to HF Space: {space_url}")
        client = Client(space_url)

        # Gradio's predict() uploads the file and calls process_video
        result = client.predict(
            handle_file(video_path),
            api_name="/predict",
        )

        if isinstance(result, str):
            import json
            result = json.loads(result)

        return _normalize_result(result, job_id)

    except ImportError:
        logging.error("gradio_client not installed. Run: pip install gradio_client")
        return {"error": "gradio_client library not installed"}
    except Exception as e:
        logging.error(f"Gradio client call failed: {e}")
        return {"error": str(e)}


def _analyze_via_grpc(host: str, video_path: str, job_id: str):
    """Call the gRPC-based ML server (local development / Docker Compose)."""
    if not video_detector_pb2 or not grpc:
        return {"error": "gRPC proto files not found"}

    channel = grpc.insecure_channel(host)
    stub = video_detector_pb2_grpc.VideoDetectorServiceStub(channel)

    try:
        response = stub.AnalyzeVideo(video_detector_pb2.AnalyzeRequest(
            video_path=video_path,
            job_id=job_id
        ))
        return _normalize_result({
            "job_id": response.job_id,
            "ai_probability": response.ai_probability,
            "confidence": response.confidence,
            "summary": response.summary,
            "detectors": [
                {
                    "name": d.name,
                    "ai_score": d.ai_score,
                    "confidence": d.confidence,
                    "reason": d.reason
                } for d in response.detectors
            ]
        }, job_id)
    except grpc.RpcError as e:
        logging.error(f"gRPC call failed: {e}")
        return {"error": str(e)}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(analyze_video("/path/to/test.mp4", "job_123"))
