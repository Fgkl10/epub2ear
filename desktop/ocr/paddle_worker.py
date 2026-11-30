"""Chinese OCR worker (decision D-054): PaddleOCR (PP-OCRv5) in its own venv, run as a child process.

Standalone on purpose: it runs with .venv-ocr-zh's Python (requirements-ocr-zh.txt), which has PaddleOCR and numpy
but none of the project's other packages, so it imports nothing from `desktop`. Paddle's CUDA libraries then never
load next to torch's, and its GPU memory is freed when the process ends, before the TTS model loads.

Protocol, one JSON object per line:
  worker -> {"ready": true, "device": "gpu" | "cpu"} once the model is loaded, or {"error": "..."}
  parent -> {"image": "<path to an .npy RGB page image>"}
  worker -> {"lines": [{"text": str, "box": [x0, y0, x1, y1] (0..1 of the image), "conf": float}, ...]}
            or {"error": "..."}
  parent -> {"quit": true} (or closes stdin)
Everything Paddle prints goes to stderr: stdout carries only these replies.
"""
import json
import os
import sys


def main() -> None:
    reply = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    os.dup2(2, 1)  # library output (Python or C) on fd 1 now lands on stderr
    sys.stdout = sys.stderr

    def send(obj: dict) -> None:
        reply.write(json.dumps(obj, ensure_ascii=False) + "\n")

    try:
        import numpy as np
        import paddle
        from paddleocr import PaddleOCR

        device = "gpu" if paddle.device.is_compiled_with_cuda() and paddle.device.cuda.device_count() else "cpu"
        # enable_mkldnn=False: Paddle 3.3's oneDNN path fails on Windows ("ConvertPirAttribute2RuntimeAttribute")
        ocr = PaddleOCR(use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False,
                        enable_mkldnn=False, device=device)
    except Exception as e:  # noqa: BLE001 - reported to the parent, which explains the install
        send({"error": f"{type(e).__name__}: {e}"})
        return
    send({"ready": True, "device": device})
    for raw in sys.stdin:
        request = json.loads(raw)
        if request.get("quit"):
            break
        try:
            img = np.load(request["image"])
            h, w = img.shape[:2]
            res = ocr.predict(np.ascontiguousarray(img[:, :, ::-1]))[0]  # Paddle takes BGR
            lines = [{"text": text, "conf": float(score),
                      "box": [float(poly[:, 0].min()) / w, float(poly[:, 1].min()) / h,
                              float(poly[:, 0].max()) / w, float(poly[:, 1].max()) / h]}
                     for poly, text, score in zip(res["rec_polys"], res["rec_texts"], res["rec_scores"])]
            send({"lines": lines})
        except Exception as e:  # noqa: BLE001 - one bad page shouldn't kill the worker silently
            send({"error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    main()
