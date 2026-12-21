"""Paired measurements of full instructions vs short bilingual topic labels."""

import argparse
import asyncio
import json
import statistics
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import httpx

from agent.contracts import Ask
from agent.pipeline import Settings, advise

ROOT = Path(__file__).resolve().parents[1]
# Fixed synthetic cases. Each label is the expected playbook action.
CASES = [
    ("ar", "support", "تواصل العميل مع الدعم ثلاث مرات. كيف نتابع مشكلته؟"),
    ("en", "billing", "Can we help this customer understand the charges on their bill?"),
    ("ar", "contract", "يريد العميل معرفة خيارات تجديد العقد، بماذا ننصحه؟"),
    ("en", "connection", "The internet connection drops every evening. What should we check?"),
    ("ar", "billing", "يستفسر العميل عن رسوم الفاتورة. ما الخطوة المناسبة؟"),
    ("en", "support", "The customer has three unresolved support tickets. What should we do?"),
    ("ar", "connection", "يشكو العميل من انقطاع الإنترنت كل مساء. ما الخطوة التالية؟"),
    ("en", "contract", "The customer wants to compare contract renewal options. What do we do?"),
]


def make_request(lang, expected, question):
    sample = "ar" if expected in ("support", "connection") else "en"
    body = json.loads((ROOT / f"examples/request-{sample}.json").read_text(encoding="utf-8"))
    return Ask.model_validate({**body, "question": question, "language": lang})


def summarize(rows, hourly_usd):
    seconds = [row["seconds"] for row in rows]
    mean = statistics.mean(seconds)
    return {
        "requests": len(rows),
        "correct": sum(r["actual"] == r["expected"] for r in rows),
        "arabic_correct": sum(r["actual"] == r["expected"] for r in rows if r["lang"] == "ar"),
        "mean_input_tokens": statistics.mean(r["input_tokens"] for r in rows),
        "mean_output_tokens": statistics.mean(r["output_tokens"] for r in rows),
        "mean_seconds": round(mean, 4),
        "median_seconds": round(statistics.median(seconds), 4),
        "usd_per_request": round(hourly_usd * mean / 3600, 8),
        "usd_per_1000": round(hourly_usd * mean / 3.6, 5),
    }


async def measure(cfg: Settings, hourly_usd: float, repeats: int):
    rows = []
    async with httpx.AsyncClient(trust_env=False) as client:
        version = await client.get(f"{cfg.ollama_url}/api/version")
        version.raise_for_status()
        tags = await client.get(f"{cfg.ollama_url}/api/tags")
        tags.raise_for_status()
        digest = next((m["digest"] for m in tags.json()["models"] if m["name"] == cfg.model), None)
        warm = await advise(client, cfg, make_request("en", "billing", "How can I explain a bill?"))
        for repeat in range(repeats):
            for index, (lang, expected, question) in enumerate(CASES):
                ask = make_request(lang, expected, question)
                first_compact = (repeat + index // 2) % 2 == 1
                for compact in (first_compact, not first_compact):
                    start = perf_counter()
                    response = await advise(client, cfg, ask, compact=compact)
                    elapsed = perf_counter() - start
                    if response.model_version != warm.model_version:
                        raise RuntimeError("Project 1 version changed during the experiment")
                    rows.append(
                        {
                            "case": index + 1,
                            "repeat": repeat + 1,
                            "lang": lang,
                            "variant": "compact" if compact else "full",
                            "expected": expected,
                            "actual": response.action_id,
                            "input_tokens": response.input_tokens,
                            "output_tokens": response.output_tokens,
                            "seconds": round(elapsed, 6),
                        }
                    )
    return {
        "finished_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "ollama_version": version.json()["version"],
        "model": cfg.model,
        "model_digest": digest,
        "predict_version": warm.model_version,
        "assumed_usd_per_hour": hourly_usd,
        "summary": {
            mode: summarize([r for r in rows if r["variant"] == mode], hourly_usd)
            for mode in ("full", "compact")
        },
        "measurements": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=Settings.from_env().model)
    parser.add_argument("--hourly-usd", type=float, required=True)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.hourly_usd <= 0 or args.repeats < 1:
        parser.error("Use a positive hourly rate and at least one repeat.")
    cfg = replace(Settings.from_env(), model=args.model)
    report = asyncio.run(measure(cfg, args.hourly_usd, args.repeats))
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
