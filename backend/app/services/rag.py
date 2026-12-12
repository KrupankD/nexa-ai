import csv
import io
import json
import math
import statistics
import zipfile
from pathlib import Path
from fastapi import HTTPException
from .. import config
from . import provider

MAX_BYTES = 4 * 1024**2
MAX_CHUNKS = 300
EMBED_ID = f"{config.PROVIDER}/{config.EMBED}"


def parse(name, raw):
    ext = Path(name).suffix.lower()
    pages, stats = [], None
    try:
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError
        if ext == ".pdf" and raw.startswith(b"%PDF-"):
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw), strict=True)
            if reader.is_encrypted or len(reader.pages) > 150:
                raise ValueError
            for i, page in enumerate(reader.pages, 1):
                pages.append((i, page.extract_text() or ""))
        elif ext == ".docx":
            from docx import Document

            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if (
                    sum(x.file_size for x in archive.infolist()) > 20 * 1024**2
                    or len(archive.infolist()) > 1000
                ):
                    raise ValueError
            doc = Document(io.BytesIO(raw))
            parts = [p.text for p in doc.paragraphs]
            parts.extend(
                " | ".join(cell.text for cell in row.cells)
                for table in doc.tables
                for row in table.rows
            )
            pages = [(None, "\n".join(parts))]
        elif ext in (".txt", ".csv"):
            text = raw.decode("utf-8-sig")
            if "\x00" in text:
                raise ValueError
            pages = [(None, text)]
            if ext == ".csv":
                rows = csv.reader(io.StringIO(text), strict=True)
                header = next(rows)
                if (
                    not 0 < len(header) <= 100
                    or len(set(header)) != len(header)
                    or any(not h.strip() for h in header)
                ):
                    raise ValueError
                values = {h: [] for h in header}
                numeric = set(header)
                count = 0
                for row in rows:
                    if len(row) != len(header) or count >= 10000:
                        raise ValueError
                    count += 1
                    for h, v in zip(header, row):
                        if v.strip() and h in numeric:
                            try:
                                number = float(v)
                                if not math.isfinite(number):
                                    raise ValueError
                                values[h].append(number)
                            except ValueError:
                                numeric.discard(h)
                stats = {
                    "rows": count,
                    "columns": header,
                    "numeric": {
                        h: {
                            "count": len(a),
                            "mean": statistics.mean(a),
                            "min": min(a),
                            "max": max(a),
                            "median": statistics.median(a),
                        }
                        for h, a in values.items()
                        if h in numeric and a
                    },
                }
        else:
            raise ValueError
        chunks = []
        for page, text in pages:
            words = text.split()
            for i in range(0, len(words), 130):
                passage = " ".join(words[i : i + 160])
                if len(passage) > 16000:
                    raise ValueError
                chunks.append({"page": page, "text": passage})
                if i + 160 >= len(words):
                    break
        if not 0 < len(chunks) <= MAX_CHUNKS:
            raise ValueError
        return chunks, stats
    except Exception as exc:
        raise HTTPException(
            422,
            "Unreadable, empty or oversized document. Use a text-based PDF, DOCX, UTF-8 TXT or rectangular CSV.",
        ) from exc


async def build(chunks):
    import faiss

    vectors = await provider.embed([p["text"] for p in chunks])
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return faiss.serialize_index(index).tobytes()


async def retrieve(docs, query, k=4):
    import faiss
    import numpy as np

    vector = await provider.embed([query])
    faiss.normalize_L2(vector)
    hits = []
    for doc in docs:
        if doc["embedding"] != EMBED_ID:
            raise ValueError(
                "Embedding configuration changed. Upload documents in a new chat."
            )
        index = faiss.deserialize_index(np.frombuffer(doc["index_data"], dtype="uint8"))
        scores, ids = index.search(vector, min(k, index.ntotal))
        chunks = json.loads(doc["chunks"])
        for score, idx in zip(scores[0], ids[0]):
            if score >= 0.25:
                hits.append((float(score), {"name": doc["name"], **chunks[int(idx)]}))
    return [hit for _, hit in sorted(hits, key=lambda x: -x[0])[:k]]
