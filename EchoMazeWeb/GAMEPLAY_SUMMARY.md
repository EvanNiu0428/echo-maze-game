# Echo Maze 当前玩法总结

这份总结以当前仓库代码为准，`/Users/evan/Desktop/content.md` 只作为参考。两者最大的差异是：当前 Web 版没有账号注册界面，也没有按账号分文件存档；UI 是 canvas 菜单，流程是 `Mode -> Difficulty -> Options -> Playing`。

## 菜单与模式

- 主菜单：`1. Survival`、`2. Level`、`3. Watch AI (Hard)`、`L. Load Game`。
- `Survival`：没有终点，目标是尽量生存、得分、击杀敌人和捡能量。
- `Level`：会生成一个终点，到达终点胜利。
- `Watch AI (Hard)`：自动进入 hard 难度、关闭 Bright/God，由 AI 接管。
- Survival/Level 进入后先选难度：Easy、Normal、Hard；再选两个开关：Bright Mode 和 God Mode。

## 操作

- `W/A/S/D`：移动。
- `Space`：发出 ping，照亮迷宫。
- `Shift`：冲刺，消耗能量。
- `N`：按最近移动方向射击。
- `S`：保存到 `localStorage.echoMazeSave`。
- `L`：读取本地保存。
- `ESC`：返回菜单。
- 死亡或通关后按 `R` 返回菜单。

## 迷宫

- 单元格大小是 `80px`，chunk 大小是 `10 x 10` 个单元格。
- 每个 chunk 用深度优先搜索生成迷宫。
- chunk 边界会在中点打通上下左右出口，保证跨 chunk 可以连通。
- 迷宫使用随机种子生成，保存时会记录 seed。

## 视野与 ping

- 默认不是全亮，墙和道具只有在可见格中绘制。
- ping 从玩家位置发出圆环，逐渐扩张并揭示路径。
- 可见格会保持约 60 帧，然后按难度 fade rate 衰减。
- Bright Mode 会持续照亮玩家附近大范围区域。

## 能量

- 移动每帧消耗 `energyDrain`。
- ping、dash 都消耗能量，God Mode 下成本为 0。
- 捡能量点恢复 40 点能量并加 20 分。
- 击杀敌人加 100 分，并按难度恢复少量能量。
- 能量耗尽会失败。

## 战斗与敌人

- 子弹沿 `lastMoveDir` 发射。
- 子弹撞墙反弹，最多 6 次。
- 子弹伤害 50，敌人血量 100，通常两枪击杀。
- 敌人按 chunk 生成，hard 下每个新 chunk 生成 2-4 个。
- 敌人进入追击后用 BFS 沿迷宫路径追玩家。
- 玩家和敌人距离小于 28px 时游戏结束。

## Hard 参数

Hard 来自 `DIFFICULTY_CONFIG.HARD`：

- 敌人速度：`2.0`
- 敌人触发距离：`600`
- 玩家最大速度：`2.8`
- 可见衰减：`0.96`
- ping 半径：`600`
- ping 速度：`12`
- ping 消耗：`15`
- dash 消耗：`30`
- dash 冷却：`60`
- 移动能耗：`0.02`
- 每 chunk 敌人：`2-4`
- 能量点概率：`0.4`
- 击杀恢复能量：`10`

## 本地 AI 训练

已新增 `ai_training/` 本地训练闭环：

- `echo_maze_env.py`：复刻当前 JS hard 机制的 Python 模拟环境。
- `train_policy.py`：生成专家轨迹、训练本地 tiny transformer 策略模型，并导出 SFT JSONL。
- `evaluate_policy.py`：在 hard 模拟环境中评估策略生存帧数。
- `serve_policy.py`：启动 `http://127.0.0.1:8765`，供浏览器 Watch AI 调用。

当前已训练 checkpoint：

- `trained_models/echo_maze_hard_policy.pt`
- 训练数据：`ai_training/data/hard_expert.jsonl`
- LLM 指令微调数据：`ai_training/data/hard_sft.jsonl`

