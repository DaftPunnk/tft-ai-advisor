"""
查询 TFT_AI v2 RAG 知识库
Query the TFT_AI v2 RAG knowledge base

用法 / Usage:
    python scripts/query_knowledge.py "Dark Star 是什么"
"""
import sys
import time
from pathlib import Path

# 路径相对仓库根目录解析,这样从任何目录运行都行
# Resolve paths relative to the repo root, so the script works from any cwd
REPO_ROOT = Path(__file__).resolve().parent.parent
CHROMA_DB_PATH = REPO_ROOT / "data" / "chroma_db"

EMBED_MODEL_NAME = "all-MiniLM-L6-v2"
COLLECTIONS = ["tft_champions", "tft_traits"]
TOP_K = 3


def query(question: str) -> None:
    print("=" * 60)
    print(f"Query: {question}")
    print("=" * 60)

    # 1. 加载 embedding 模型(和 build_knowledge.py 用同一个)
    # 1. Load embedding model (same one used by build_knowledge.py)
    print(f"\n[1/3] Loading model {EMBED_MODEL_NAME}...")
    t0 = time.perf_counter()
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBED_MODEL_NAME)
    print(f"  Model loaded ({time.perf_counter() - t0:.2f}s)")

    # 2. 把用户问题转成向量
    # 2. Encode the user question
    print("\n[2/3] Encoding query...")
    t0 = time.perf_counter()
    query_embedding = model.encode([question], convert_to_numpy=True)
    print(
        f"  Encoded: shape={query_embedding.shape} "
        f"({time.perf_counter() - t0:.2f}s)"
    )

    # 3. 在每个 collection 里查 top-K
    # 3. Query top-K from each collection
    print(f"\n[3/3] Querying ChromaDB at {CHROMA_DB_PATH}...")
    import chromadb

    if not CHROMA_DB_PATH.exists():
        print(f"  ERROR: DB path not found. Run build_knowledge.py first.")
        sys.exit(2)

    client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

    for col_name in COLLECTIONS:
        collection = client.get_collection(name=col_name)
        results = collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=TOP_K,
        )

        # query 返回的字段都是 list[list],外层是 query 数(我们只传 1 个)
        # query() returns list-of-lists; outer dim is num queries (we sent 1)
        ids = results["ids"][0]
        documents = results["documents"][0]
        distances = results["distances"][0]
        metadatas = results["metadatas"][0]

        print(f"\n--- {col_name} top-{TOP_K} (distance: lower = more similar) ---")
        for rank, (doc_id, doc, dist, meta) in enumerate(
            zip(ids, documents, distances, metadatas), start=1
        ):
            print(f"\n  [{rank}] id={doc_id}  distance={dist:.4f}")
            for line in doc.split("\n"):
                print(f"      {line}")
            print(f"      metadata: {meta}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python scripts/query_knowledge.py "<your question>"')
        sys.exit(1)
    query(sys.argv[1])
