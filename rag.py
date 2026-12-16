import hashlib
import json
import math
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
EMBED_MODEL = os.environ.get("EMBED_MODEL", "gemini-embedding-001")

POLICY_DIR = Path("policies")
CACHE_FILE = Path("embeddings_cache.json")
MAX_WORDS = 60  # small chunks keep search results focused

_index: list[dict] | None = None


def chunk_text(text: str, max_words: int = MAX_WORDS) -> list[str]:
    """Split a policy file into chunks of whole paragraphs, each starting with the file's title."""
    title, *paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    for paragraph in paragraphs:
        if current and len(" ".join(current + [paragraph]).split()) > max_words:
            chunks.append("\n".join(current))
            current = []
        current.append(paragraph)
    if current:
        chunks.append("\n".join(current))
    return [f"{title}\n{chunk}" for chunk in chunks]


def _normalise(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / length for x in vector]


def _embed(texts: list[str], task_type: str) -> list[list[float]]:
    """Embed texts, retrying a few times if the API is busy or rate limited."""
    for attempt in range(3):
        try:
            response = client.models.embed_content(
                model=EMBED_MODEL,
                contents=texts,
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=768),
            )
            return [_normalise(e.values) for e in response.embeddings]
        except Exception as e:
            if attempt == 2 or not any(c in str(e) for c in ("429", "500", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE")):
                raise
            time.sleep(15 * (attempt + 1))
    raise RuntimeError("unreachable")


def load_index() -> list[dict]:
    """Chunk every policy file and embed each chunk once. Vectors are cached by a hash of the chunk."""
    cache = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}
    chunks = []
    for path in sorted(POLICY_DIR.glob("*.txt")):
        for i, text in enumerate(chunk_text(path.read_text(encoding="utf-8")), start=1):
            key = hashlib.sha256(text.encode()).hexdigest()
            chunks.append({"chunk_id": f"{path.name}#{i}", "text": text, "key": key})

    missing = [c for c in chunks if c["key"] not in cache]
    if missing:
        for chunk, vector in zip(missing, _embed([c["text"] for c in missing], "RETRIEVAL_DOCUMENT")):
            cache[chunk["key"]] = vector
        CACHE_FILE.write_text(json.dumps(cache))

    print(f"  [index] {len(chunks)} chunks: {len(missing)} newly embedded, {len(chunks) - len(missing)} from cache")
    for chunk in chunks:
        chunk["vector"] = cache[chunk["key"]]
    return chunks


def search_policy_docs(query: str, top_k: int = 3) -> dict:
    """Find the policy chunks closest in meaning to the query."""
    global _index
    if _index is None:
        _index = load_index()
    query_vector = _embed([query], "RETRIEVAL_QUERY")[0]
    scored = sorted(
        ((sum(a * b for a, b in zip(query_vector, c["vector"])), c) for c in _index),
        key=lambda pair: pair[0],
        reverse=True,
    )[: int(top_k)]
    return {"results": [{"chunk_id": c["chunk_id"], "score": round(s, 3), "text": c["text"]} for s, c in scored]}