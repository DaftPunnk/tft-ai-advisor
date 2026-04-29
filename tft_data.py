# tft_data.py - S16 约德尔人专属数据库

# 🏆 羁绊效果 (来自你的截图)
TRAITS_INFO = {
    "Yordle": {
        2: "全员+40血 & +5%攻速 (每上一个约德尔人叠加)\n★ 3星约德尔人提供的加成翻倍 (100% more)!",
        4: "✅ 每回合第一次刷新商店，必带一张约德尔人！",
        6: "🎲 每回合获得 1 次免费 D 牌 (Free Reroll)！",
        8: "🎁 每回合获得一个约德尔福袋 (Grab Bag)！"
    }
}

# 🦸‍♂️ 英雄档案 (包含职业、费用、解锁条件)
# 注意：费用(Cost)我暂时按经验预设了，如果不对你可以手动改
CHAMPIONS_INFO = {
    # --- 1费/基础卡 ---
    "Lulu": {
        "cost": 1,
        "traits": ["Yordle", "Arcanist"],
        "desc": "基础法师"
    },
    "Rumble": {
        "cost": 1, 
        "traits": ["Yordle", "Defender"],
        "desc": "前排坦克"
    },
    "Tristana": {
        "cost": 2,
        "traits": ["Yordle", "Gunner"], # 根据经验推测，可修改
        "desc": "后排输出"
    },
    "Teemo": {
        "cost": 2,
        "traits": ["Yordle", "Longshot"], # 根据S9推测，可修改
        "desc": "蘑菇队长"
    },
    "Poppy": {
        "cost": 2,
        "traits": ["Demacia", "Yordle", "Juggernaut"],
        "desc": "🔨 解锁条件: 场上有 2件装备的[德玛西亚]或[约德尔人]"
    },
    
    # --- 高级/任务卡 (根据截图录入) ---
    "Kennen": {
        "cost": 3,
        "traits": ["Ionia", "Yordle", "Defender"],
        "desc": "⚡ 解锁条件: 场上有 8个不同星级的[艾欧尼亚]、[约德尔]或[卫士]"
    },
    "Fizz": {
        "cost": 4,
        "traits": ["Bilgewater", "Yordle", "Assassin"],
        "desc": "🐟 解锁条件: 7级 + 5个不同的[约德尔]或[比尔吉沃特]"
    },
    "Kobuko": {
        "cost": 3, # 名字叫 Kobuko & Yuumi
        "traits": ["Yordle", "Bruiser", "Invoker"],
        "desc": "😺 解锁条件: 7级 + 6个不同星级的[约德尔]、[格斗]或[神谕]"
    },
    "Veigar": {
        "cost": 4, # 大Boss
        "traits": ["Yordle", "Arcanist"],
        "desc": "🧙‍♂️ 解锁条件: 7级 + 场上有单位携带 [2个大帽] (Rabadon's Deathcaps)"
    },
    "Ziggs": {
        "cost": 5,
        "traits": ["Zaun", "Yordle", "Longshot"],
        "desc": "💣 解锁条件: 9级 + 3件装备的[约德尔]或[祖安]"
    }
}

def get_champion_details(name):
    """查字典的小工具"""
    return CHAMPIONS_INFO.get(name, {"cost": 0, "traits": [], "desc": ""})