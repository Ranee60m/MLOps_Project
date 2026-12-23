"""Send example requests to a running agent and print each status and trace ID.

The English example is a low-risk customer and the Arabic one is high-risk, so changing the mix
between two 30-minute windows moves the drift panel.
"""

import argparse
import json
import time
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent-url", default="http://127.0.0.1:8000")
    parser.add_argument("--low", type=int, default=1, help="low-risk requests")
    parser.add_argument("--high", type=int, default=0, help="high-risk requests")
    parser.add_argument("--pause", type=float, default=0, help="seconds between requests")
    args = parser.parse_args()
    examples = Path(__file__).resolve().parents[1] / "examples"
    with httpx.Client(base_url=args.agent_url, timeout=110, trust_env=False) as client:
        for lang, count in (("en", args.low), ("ar", args.high)):
            body = json.loads((examples / f"request-{lang}.json").read_text(encoding="utf-8"))
            for _ in range(count):
                reply = client.post("/ask", json=body)
                print(reply.status_code, reply.headers.get("X-Trace-ID"), flush=True)
                time.sleep(args.pause)


if __name__ == "__main__":
    main()
