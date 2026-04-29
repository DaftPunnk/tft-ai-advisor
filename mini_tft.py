import gymnasium as gym
from gymnasium import spaces
import numpy as np
import random

# -----------------------------------------
# 1. 英雄与战斗 (逻辑不变)
# -----------------------------------------
class Hero:
    def __init__(self, name, hp, attack):
        self.name = name
        self.max_hp = hp
        self.current_hp = hp
        self.attack = attack

    def is_alive(self): return self.current_hp > 0
    def reset(self): self.current_hp = self.max_hp

def simulate_battle(hero_a, hero_b):
    hero_a.reset()
    hero_b.reset()
    while hero_a.is_alive() and hero_b.is_alive():
        hero_b.current_hp -= hero_a.attack
        if not hero_b.is_alive(): return 1
        hero_a.current_hp -= hero_b.attack
        if not hero_a.is_alive(): return -1
    return 0

# -----------------------------------------
# 3.1 版本：加入利息机制 (Economy)
# -----------------------------------------
class MiniTFTEnv(gym.Env):
    def __init__(self):
        super(MiniTFTEnv, self).__init__()
        
        self.action_space = spaces.Discrete(2) # 0:不买, 1:买
        # 观察空间不变
        self.observation_space = spaces.Box(low=0, high=100, shape=(4,), dtype=np.float32)
        self.shop_card = 0 

    def reset(self, seed=None, options=None):
        self.gold = 5        # <--- 修改点1: 开局变穷了 (原来是10)
        self.red_cards = 0   
        self.blue_cards = 0  
        self.rounds = 0
        self._refresh_shop()
        return self._get_obs(), {}

    def _refresh_shop(self):
        self.shop_card = random.choice([1, 2])

    def _get_obs(self):
        return np.array([self.gold, self.red_cards, self.blue_cards, self.shop_card], dtype=np.float32)

    def calculate_stats(self):
        # 基础属性
        hp = 100 + (self.blue_cards * 20)
        atk = 10 + (self.red_cards * 5)
        
        # 羁绊加成
        if self.red_cards >= 3: atk *= 2.0  # <--- 修改点2: 需要3张才能激活强力羁绊
        if self.blue_cards >= 3: hp *= 2.0
            
        return hp, atk

    def step(self, action):
        self.rounds += 1
        reward = 0
        
        # --- 购买逻辑 ---
        card_price = 4 # <--- 修改点3: 卡牌涨价了 (原来是3)
        
        if action == 1:
            if self.gold >= card_price:
                self.gold -= card_price
                if self.shop_card == 1: self.red_cards += 1
                if self.shop_card == 2: self.blue_cards += 1
            else:
                reward -= 0.1 # 想买但没钱，轻微惩罚
        
        # --- 核心：利息结算 ---
        interest = int(self.gold / 5) # 每5块钱给1块利息
        if interest > 5: interest = 5 # 利息封顶
        
        income = 2 + interest # <--- 只有存钱，这回合收入才会高
        self.gold += income
        
        self._refresh_shop()

        # --- 结算 ---
        done = False
        if self.rounds >= 20: # <--- 修改点4: 延长到20回合，让利息滚起来
            final_hp, final_atk = self.calculate_stats()
            
            my_hero = Hero("AI", final_hp, final_atk)
            boss = Hero("Boss", 500, 40) # Boss 也变强了
            
            if simulate_battle(my_hero, boss) == 1:
                reward += 100
            else:
                reward -= 50
            done = True
        
        return self._get_obs(), reward, done, False, {}