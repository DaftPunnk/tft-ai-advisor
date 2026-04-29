import gymnasium as gym
from stable_baselines3 import PPO
from mini_tft import MiniTFTEnv

env = MiniTFTEnv()
model = PPO("MlpPolicy", env, verbose=1, learning_rate=0.0003)

print("----- 3.1 经济战训练开始 -----")
# 增加到 50,000 次，因为“学会省钱”是违背人性的，比较难学
model.learn(total_timesteps=50000) 
print("----- 训练结束 -----")

# --- 验证环节 ---
print("\n----- 最终阵容检查 -----")
obs, _ = env.reset()
done = False

card_names = {1: "🟥红卡(攻)", 2: "🟦蓝卡(防)"}

while not done:
    current_card = int(obs[3])
    card_str = card_names.get(current_card, "未知")
    
    action, _ = model.predict(obs, deterministic=True)
    action_str = "✅ 买入" if action == 1 else "❌ 跳过"
    
    print(f"商店:{card_str} | 已有: 红{int(obs[1])}/蓝{int(obs[2])} | 决策:{action_str}")
    
    obs, reward, done, _, _ = env.step(action)

# 最终计算
hp, atk = env.calculate_stats()
print("-" * 30)
print(f"最终面板: 血量 {hp} | 攻击 {atk}")
if env.red_cards >= 2: print(">>> 激活了【狂战士】羁绊！(攻击暴涨)")
if env.blue_cards >= 2: print(">>> 激活了【卫士】羁绊！(血量加倍)")

if reward > 0:
    print("结果: 🏆 胜利！AI 懂得了阵容搭配！")
else:
    print("结果: ☠️ 失败。AI 成了杂技团(什么都买没凑出羁绊)。")