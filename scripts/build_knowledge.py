"""
构建 TFT_AI v2 的 RAG 知识库
Build the RAG knowledge base for TFT_AI v2

流程 / Pipeline:
1. 读取 4 个数据源(3 个 JSON + 1 个 markdown)
   Read 4 data sources (3 JSON + 1 markdown)
2. 切片成 chunks(每个英雄/羁绊/物品 1 个 chunk)
   Slice into chunks (1 chunk per champion/trait/item)
3. 用 sentence-transformers 转成向量
   Convert to vectors using sentence-transformers
4. 存进 ChromaDB
   Store in ChromaDB
"""
import json
import time
from pathlib import Path

# 数据文件路径(以 D:\TFT_AI 为根目录运行)
# Data file paths (run script from D:\TFT_AI root)
DATA_DIR = Path("data")
CHAMPIONS_FILE = DATA_DIR / "champions_s17.json"
TRAITS_FILE = DATA_DIR / "traits_s17.json"
ITEMS_FILE = DATA_DIR / "items_s17.json"
TRAITS_DETAILED_FILE = DATA_DIR / "traits_s17_detailed.md"

# ChromaDB 存储位置 / ChromaDB storage location
CHROMA_DB_PATH = DATA_DIR / "chroma_db"

# Embedding 模型 / Embedding model
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"


def load_json(path: Path) -> dict:
    """读取 JSON 文件 / Load a JSON file"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_text(path: Path) -> str:
    """读取文本文件(用于 markdown)/ Load a text file (for markdown)"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def build_champion_chunks(champions: dict) -> list[dict]:
    """把英雄数据切成 chunks / Convert champion data into chunks

    traits 字段由 fetch_riot_data.py 从 CommunityDragon 写进 JSON
    The `traits` field is populated into the JSON by fetch_riot_data.py (via CommunityDragon)

    metadata 只保留 ChromaDB 支持的标量类型(str/int/float/bool),所以 traits 列表
    转成逗号分隔字符串存进 metadata
    Chroma metadata only accepts scalar types, so traits list is joined into a
    comma-separated string before being stored as metadata
    """
    chunks = []
    for champ_id, data in champions.items():
        traits = data.get("traits", [])
        traits_str = ", ".join(traits) if traits else "(none)"

        text = (
            f"Champion: {data['name']} ({data['cost']}-cost)\n"
            f"ID: {champ_id}\n"
            f"Tier: {data['tier']}\n"
            f"Traits: {traits_str}"
        )
        chunks.append({
            "id": champ_id,
            "text": text,
            "type": "champion",
            "metadata": {
                "name": data["name"],
                "cost": data["cost"],
                "tier": data["tier"],
                "traits": ", ".join(traits),
            },
        })
    return chunks


def build_trait_chunks_basic(traits: dict) -> list[dict]:
    """把 trait 基础数据切成 chunks / Convert basic trait data into chunks

    排除两类条目 / Exclude two kinds of entries:
    1. TFT17_Stargazer_* 变种(7 个,name 都是 "Stargazer",会和主 trait 冲突)
       TFT17_Stargazer_* variants (7 entries, all named "Stargazer", collide with the main trait)
    2. TFT17_MissFortuneUndeterminedTrait —— UI 占位符 "Choose Trait"
       TFT17_MissFortuneUndeterminedTrait — UI placeholder "Choose Trait"
    """
    chunks = []
    for trait_id, data in traits.items():
        if trait_id.startswith("TFT17_Stargazer_"):
            continue
        if trait_id == "TFT17_MissFortuneUndeterminedTrait":
            continue

        text = (
            f"Trait: {data['name']}\n"
            f"ID: {trait_id}"
        )
        chunks.append({
            "id": trait_id,
            "text": text,
            "type": "trait",
            "metadata": {
                "name": data["name"],
            },
        })
    return chunks


if __name__ == "__main__":
    print("=" * 60)
    print("Building TFT_AI v2 RAG knowledge base")
    print("=" * 60)

    # 第 1 步:读 4 个数据源
    # Step 1: Read 4 data sources
    print("\n[Step 1] Loading data sources...")

    champions = load_json(CHAMPIONS_FILE)
    print(f"  Champions: {len(champions)} entries")

    traits = load_json(TRAITS_FILE)
    print(f"  Traits: {len(traits)} entries")

    items = load_json(ITEMS_FILE)
    print(f"  Items: {len(items)} entries (skipped — too shallow)")

    traits_detailed_text = load_text(TRAITS_DETAILED_FILE)
    print(f"  Traits detailed markdown: {len(traits_detailed_text)} characters")

    print("[Step 1 OK] Data loaded.")

    # 第 2 步:切片成 chunks
    # Step 2: Slice into chunks
    print("\n[Step 2] Building chunks...")

    champion_chunks = build_champion_chunks(champions)
    print(f"  Champion chunks: {len(champion_chunks)}")

    trait_chunks = build_trait_chunks_basic(traits)
    print(f"  Trait chunks (basic): {len(trait_chunks)}")

    # 看 1 个 champion chunk 长什么样
    # Show 1 champion chunk sample
    print("\n--- Sample champion chunk ---")
    print(champion_chunks[0]["text"])

    # 看 1 个 trait chunk 长什么样
    # Show 1 trait chunk sample
    print("\n--- Sample trait chunk ---")
    print(trait_chunks[0]["text"])

    # 看过滤后的 traits 名单
    # Show filtered trait list
    print("\n--- All filtered traits ---")
    for chunk in trait_chunks:
        print(f"  {chunk['id']}: {chunk['text'].split(chr(10))[0]}")

    # 第 3 步:生成 embeddings
    # Step 3: Generate embeddings
    print("\n[Step 3] Loading embedding model and encoding chunks...")
    from sentence_transformers import SentenceTransformer

    t0 = time.perf_counter()
    model = SentenceTransformer(EMBED_MODEL_NAME)
    print(f"  Model loaded: {EMBED_MODEL_NAME} ({time.perf_counter() - t0:.2f}s)")

    t0 = time.perf_counter()
    champion_embeddings = model.encode(
        [c["text"] for c in champion_chunks],
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    print(
        f"  Champion embeddings: shape={champion_embeddings.shape} "
        f"({time.perf_counter() - t0:.2f}s)"
    )

    t0 = time.perf_counter()
    trait_embeddings = model.encode(
        [c["text"] for c in trait_chunks],
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    print(
        f"  Trait embeddings: shape={trait_embeddings.shape} "
        f"({time.perf_counter() - t0:.2f}s)"
    )

    print("[Step 3 OK] Embeddings ready.")

    # 第 4 步:存进 ChromaDB
    # Step 4: Persist to ChromaDB
    print("\n[Step 4] Writing to ChromaDB...")
    import chromadb

    CHROMA_DB_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

    # 用 get_or_create + upsert,这样脚本可以反复运行
    # get_or_create + upsert keeps the script idempotent across re-runs
    champ_collection = client.get_or_create_collection(name="tft_champions")
    champ_collection.upsert(
        ids=[c["id"] for c in champion_chunks],
        documents=[c["text"] for c in champion_chunks],
        embeddings=champion_embeddings.tolist(),
        metadatas=[c["metadata"] for c in champion_chunks],
    )
    print(f"  tft_champions upserted: {len(champion_chunks)}")

    trait_collection = client.get_or_create_collection(name="tft_traits")
    trait_collection.upsert(
        ids=[c["id"] for c in trait_chunks],
        documents=[c["text"] for c in trait_chunks],
        embeddings=trait_embeddings.tolist(),
        metadatas=[c["metadata"] for c in trait_chunks],
    )
    print(f"  tft_traits upserted: {len(trait_chunks)}")

    # 验证:重新拉取每个 collection 的文档数
    # Verify: re-read each collection's document count
    print("\n--- ChromaDB verification ---")
    print(f"  tft_champions: {champ_collection.count()} documents")
    print(f"  tft_traits:    {trait_collection.count()} documents")
    print(f"  DB path:       {CHROMA_DB_PATH.resolve()}")

    print("[Step 4 OK] Knowledge base built.")