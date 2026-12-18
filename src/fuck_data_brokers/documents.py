"""Bounded local PDF text extraction. Raw attachments never enter the case store."""
import json
import subprocess
import sys
from pathlib import Path

LIMIT = 1024 * 1024

def extract(parts):
    result = {"count": len(parts), "status": "manual", "text": ""}
    for part in parts[:3]:
        if part.get_content_type() != "application/pdf":
            continue
        data = part.get_payload(decode=True) or b""
        if not data.startswith(b"%PDF-") or len(data) > LIMIT:
            continue
        try:
            job = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--pdf"],
                                 input=data, capture_output=True, timeout=8, check=True)
            out = json.loads(job.stdout)
            if isinstance(out.get("text"), str) and out["text"].strip():
                result.update(status="text", text=(result["text"] + "\n" + out["text"])[:12000])
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return result

def main():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    import io
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read(LIMIT + 1)), strict=True)
    if reader.is_encrypted:
        return 2
    text = ""
    for page in reader.pages[:10]:
        text += (page.extract_text() or "")[:12000 - len(text)]
        if len(text) >= 12000:
            break
    print(json.dumps({"text": text}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
