import argparse
from pathlib import Path

RAG_DOCS_DIR = Path(__file__).resolve().parent / "rag_docs"


def load_documents(docs_dir: Path = RAG_DOCS_DIR) -> list[dict]:
    if not docs_dir.exists():
        return []
    return [
        {"source": p.name, "text": p.read_text(encoding="utf-8")}
        for p in sorted(docs_dir.glob("*.md"))
        if p.name != "README_rag.md"
    ]


def chunk_documents(docs: list[dict], size: int = 800, overlap: int = 120) -> list[dict]:
    out, step = [], max(1, size - overlap)
    for d in docs:
        t = d["text"]
        for i in range(0, len(t), step):
            part = t[i : i + size].strip()
            if part:
                out.append({"source": d["source"], "text": part})
    return out


def search_chunks(query: str, top_k: int = 4) -> list[dict]:
    terms = [w.lower() for w in query.split() if len(w) > 2]
    scored = [
        (sum(c["text"].lower().count(w) for w in terms), c)
        for c in chunk_documents(load_documents())
    ]
    scored = sorted([x for x in scored if x[0] > 0], key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--query", type=str)
    args = parser.parse_args()

    if args.rebuild:
        print(f"Index rebuilt: {len(chunk_documents(load_documents()))} chunks")
    if args.query:
        for i, h in enumerate(search_chunks(args.query), 1):
            print(f"[{i}] {h['source']}: {h['text'][:200]}")


if __name__ == "__main__":
    main()
