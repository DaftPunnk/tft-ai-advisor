"""
拉取 Data Dragon API 的 TFT 数据
Fetch TFT data from Data Dragon API
"""
import json
import re
from pathlib import Path

import requests

# Data Dragon 的版本信息 endpoint
# Data Dragon versions endpoint
VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"

# 英雄数据的 URL 模板,{version} 会被实际版本号替换
# Champion data URL template, {version} gets replaced with actual version
CHAMPION_URL_TEMPLATE = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/tft-champion.json"

# 羁绊数据的 URL 模板
# Trait data URL template
TRAIT_URL_TEMPLATE = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/tft-trait.json"

# 装备数据的 URL 模板
# Item data URL template
ITEM_URL_TEMPLATE = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/tft-item.json"

# CommunityDragon TFT 数据(Data Dragon 的 tft-champion.json 不带 traits,这里补)
# CommunityDragon TFT data (Data Dragon's tft-champion.json lacks per-champion traits)
COMMUNITY_DRAGON_TFT_URL = "https://raw.communitydragon.org/latest/cdragon/tft/en_us.json"


def get_latest_version() -> str:
    """获取最新游戏版本号 / Get the latest game version number"""
    response = requests.get(VERSIONS_URL)
    response.raise_for_status()
    versions = response.json()
    return versions[0]


def fetch_champions(version: str) -> dict:
    """根据版本号拉取所有英雄数据 / Fetch all champion data for a given version"""
    url = CHAMPION_URL_TEMPLATE.format(version=version)
    response = requests.get(url)
    response.raise_for_status()
    return response.json()


def fetch_traits(version: str) -> dict:
    """根据版本号拉取所有羁绊数据 / Fetch all trait data for a given version"""
    url = TRAIT_URL_TEMPLATE.format(version=version)
    response = requests.get(url)
    response.raise_for_status()
    return response.json()


def fetch_items(version: str) -> dict:
    """根据版本号拉取所有装备数据 / Fetch all item data for a given version"""
    url = ITEM_URL_TEMPLATE.format(version=version)
    response = requests.get(url)
    response.raise_for_status()
    return response.json()


def fetch_champion_traits_from_cdragon(set_number: str) -> dict[str, list[str]]:
    """从 CommunityDragon 拉取 {apiName: [trait display names]} 映射
    Pull {apiName: [trait display names]} mapping from CommunityDragon.

    Data Dragon 的 tft-champion.json 不含每个英雄所属羁绊,CommunityDragon 有
    Data Dragon's tft-champion.json lacks per-champion traits; CommunityDragon has them
    """
    response = requests.get(COMMUNITY_DRAGON_TFT_URL, timeout=60)
    response.raise_for_status()
    payload = response.json()

    set_block = payload.get("sets", {}).get(set_number, {})
    champions = set_block.get("champions", [])

    mapping: dict[str, list[str]] = {}
    for champ in champions:
        api_name = champ.get("apiName")
        traits = champ.get("traits", [])
        if api_name:
            mapping[api_name] = list(traits)
    return mapping


if __name__ == "__main__":
    version = get_latest_version()
    print(f"Latest version: {version}\n")

    champions_data = fetch_champions(version)
    champions = champions_data.get("data", {})

    # 过滤 Set 17 对战英雄
    # Filter Set 17 combat champions
    #
    # 保留两个特殊条目:
    # Notes on two special entries kept:
    # - TFT17_IvernMinion (Meepsie): 2 费商店英雄,游戏内显示名 Meepsie
    #   TFT17_IvernMinion (Meepsie): 2-cost shop champion, displays as "Meepsie" in game
    # - TFT17_MissFortune_TraitClone: Miss Fortune 的 Replicator Mode 复制单位,
    #   是 MF 核心机制 (Gun Goddess Arsenal: Conduit/Challenger/Replicator 三模式) 的一部分
    #   TFT17_MissFortune_TraitClone: clone unit from MF's Replicator Mode,
    #   part of MF's core mechanic (Gun Goddess Arsenal: 3 modes — Conduit/Challenger/Replicator)
    #
    # 排除:
    # Excluded:
    # - 含 "Enemy" (boss 单位,如 Apex Primordian)
    #   Contains "Enemy" (boss units like Apex Primordian)
    # - 含 "FakeUnit" (机制单位,如 DarkStar_FakeUnit 小黑洞)
    #   Contains "FakeUnit" (mechanic units like DarkStar_FakeUnit Mini Black Hole)
    set17_combat = {}
    for key, value in champions.items():
        champ_id = value.get("id", "")
        if not champ_id.startswith("TFT17_"):
            continue
        if "Enemy" in champ_id or "FakeUnit" in champ_id:
            continue
        set17_combat[champ_id] = value

    print(f"Set 17 combat champions: {len(set17_combat)}")

    # 从 CommunityDragon 补 traits 字段(Data Dragon 不提供)
    # Enrich with traits from CommunityDragon (Data Dragon doesn't carry them)
    print("\nFetching champion traits from CommunityDragon...")
    cdragon_traits = fetch_champion_traits_from_cdragon("17")
    print(f"CommunityDragon set 17 champion records: {len(cdragon_traits)}")

    missing_in_cdragon: list[str] = []
    for champ_id, value in set17_combat.items():
        if champ_id in cdragon_traits:
            value["traits"] = cdragon_traits[champ_id]
        else:
            value["traits"] = []
            missing_in_cdragon.append(champ_id)

    if missing_in_cdragon:
        print(
            f"WARN: {len(missing_in_cdragon)} champion(s) have no CDragon traits "
            f"entry, defaulted to []: {missing_in_cdragon}"
        )

    # 存到 data/champions_s17.json
    # Save to data/champions_s17.json
    output_path = Path("data") / "champions_s17.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(set17_combat, f, ensure_ascii=False, indent=2)

    print(f"Saved to {output_path}")

    # === 探查 traits 数据结构 ===
    # === Inspect traits data structure ===
    # 暂不过滤、不保存,只 print 前 5 个条目看字段长什么样
    # Don't filter or save yet — just print the first 5 entries to see the schema
    print("\n--- Traits raw sample (first 5 entries) ---")
    traits_data = fetch_traits(version)
    traits = traits_data.get("data", {})
    for i, (key, value) in enumerate(traits.items()):
        if i >= 5:
            break
        print(f"\n[{key}]")
        print(json.dumps(value, ensure_ascii=False, indent=2))
    print(f"\nTotal traits in payload: {len(traits)}")

    # 过滤 Set 17 羁绊
    # Filter Set 17 traits
    # 规则:id 以 "TFT17_" 开头,且不含 "Tutorial"(教程用的占位羁绊不要)
    # Rules: id starts with "TFT17_" AND does NOT contain "Tutorial"
    # (Tutorial entries are placeholder traits used in the in-game tutorial)
    set17_traits = {}
    for key, value in traits.items():
        trait_id = value.get("id", "")
        if not trait_id.startswith("TFT17_"):
            continue
        if "Tutorial" in trait_id:
            continue
        set17_traits[trait_id] = value

    print(f"\nSet 17 traits: {len(set17_traits)}")

    # 存到 data/traits_s17.json
    # Save to data/traits_s17.json
    traits_output = Path("data") / "traits_s17.json"
    traits_output.parent.mkdir(parents=True, exist_ok=True)
    with open(traits_output, "w", encoding="utf-8") as f:
        json.dump(set17_traits, f, ensure_ascii=False, indent=2)

    print(f"Saved to {traits_output}")

    # === 探查 items 数据结构 ===
    # === Inspect items data structure ===
    # 同样,不过滤、不保存,只 print 前 5 个条目
    # Same — no filter, no save, just print first 5 entries
    print("\n--- Items raw sample (first 5 entries) ---")
    items_data = fetch_items(version)
    items = items_data.get("data", {})
    for i, (key, value) in enumerate(items.items()):
        if i >= 5:
            break
        print(f"\n[{key}]")
        print(json.dumps(value, ensure_ascii=False, indent=2))
    print(f"\nTotal items in payload: {len(items)}")

    # 探查 items 命名规律
    # Inspect items naming conventions
    # 取每个 id 第一个下划线之前的部分作为"前缀",统计出现次数
    # Take the portion before the first underscore as the "prefix", count occurrences
    # 这样可以看出 S17 装备的 id 用哪些命名空间(如 TFT_Item_、TFT17_Item_、TFTSet17_ 等)
    # This reveals which namespaces S17 items use (e.g. TFT_Item_, TFT17_Item_, TFTSet17_, etc.)
    print("\n--- Items id prefixes (count per prefix) ---")
    prefix_counts: dict[str, int] = {}
    for key, value in items.items():
        item_id = value.get("id", "")
        prefix = item_id.split("_", 1)[0] if "_" in item_id else item_id
        prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1

    for prefix, count in sorted(prefix_counts.items(), key=lambda x: -x[1]):
        print(f"  {prefix:30s} | {count}")

    # 过滤 Set 17 装备
    # Filter Set 17 items
    #
    # 保留两类前缀:
    # Keep two prefix families:
    # - TFT17_*  : Set 17 专属装备(如本赛季独有的可制作装备、辐射装备等)
    #   TFT17_*  : Set 17 exclusive items (e.g. this set's craftable items, radiant items)
    # - TFT_*    : 跨 set 共享的基础装备(如 B.F. Sword、Recurve Bow 等组件,所有 set 通用)
    #   TFT_*    : Cross-set base items (B.F. Sword, Recurve Bow, etc. — shared across all sets)
    #
    # 排除:
    # Excluded:
    # - 其他 TFTxx_ 旧赛季数据(TFT4/5/7/9/11/14/15/16 等的历史遗留)
    #   Other TFTxx_ entries from old sets (TFT4/5/7/9/11/14/15/16 etc., historical data)
    # - TFTTutorial_* 教程占位
    #   TFTTutorial_* tutorial placeholders
    # - TFTEventCT_* 活动数据
    #   TFTEventCT_* event data
    #
    # 用正则精确匹配:^TFT(17_|_)  避免把 "TFT17_" 误判为 "TFT_" 前缀
    # Use regex ^TFT(17_|_) to precisely match the two desired prefixes
    # (prevents "TFT17_*" from being confused with the generic "TFT_*" namespace)
    item_prefix_re = re.compile(r"^TFT(17_|_)")
    set17_items = {}
    for key, value in items.items():
        item_id = value.get("id", "")
        if not item_prefix_re.match(item_id):
            continue
        set17_items[item_id] = value

    print(f"\nSet 17 items: {len(set17_items)}")

    # 存到 data/items_s17.json
    # Save to data/items_s17.json
    items_output = Path("data") / "items_s17.json"
    items_output.parent.mkdir(parents=True, exist_ok=True)
    with open(items_output, "w", encoding="utf-8") as f:
        json.dump(set17_items, f, ensure_ascii=False, indent=2)

    print(f"Saved to {items_output}")