"""Run from the repository root with python -m evaluation.run."""

import asyncio
import json
import statistics
import time
from pathlib import Path
from backend.app.config import MODELS
from backend.app.services import provider, rag


async def main():
    docs = []
    for p in sorted(Path("samples").glob("*.txt")):
        chunks, _ = rag.parse(p.name, p.read_bytes())
        docs.append(
            {
                "name": p.name,
                "embedding": rag.EMBED_ID,
                "chunks": json.dumps(chunks),
                "index_data": await rag.build(chunks),
            }
        )
    results = []
    for case in json.loads(Path("evaluation/cases.json").read_text()):
        start = time.perf_counter()
        history = case.get("history", [])
        hits = [] if history else await rag.retrieve(docs, case["question"], k=1)
        actual = {x["name"] for x in hits}
        gold = set(case["relevant"])
        answer = ""
        if not hits and not history:
            answer = "I couldn't find supporting information in the attached documents."
        else:
            prompt = provider.messages(
                "General AI Assistant" if history else "Document Question Answering",
                history,
                case["question"],
                hits,
            )
            async for text, _ in provider.stream(MODELS[0], prompt):
                answer += text
        results.append(
            {
                **case,
                "actual": answer,
                "sources": hits,
                "latency_seconds": time.perf_counter() - start,
                "precision_at_1": len(actual & gold) if gold else None,
                "recall_at_1": len(actual & gold) / len(gold) if gold else None,
                "review": {
                    "relevance": None,
                    "correctness": None,
                    "faithfulness": None,
                    "context_retention": None,
                },
            }
        )
    summary = {
        "model": MODELS[0],
        "embedding": rag.EMBED_ID,
        "average_latency_seconds": statistics.mean(
            x["latency_seconds"] for x in results
        ),
    }
    for key in ("precision_at_1", "recall_at_1"):
        summary[key] = statistics.mean(x[key] for x in results if x[key] is not None)
    Path("evaluation/run.json").write_text(
        json.dumps({"summary": summary, "cases": results}, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
