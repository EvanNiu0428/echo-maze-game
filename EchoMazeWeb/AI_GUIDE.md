# AI 自动跑功能使用指南

## 当前推荐方式：本地 hard 策略模型

本仓库现在已经包含本地训练闭环，优先使用训练好的 hard 策略服务：

```bash
python3 -m ai_training.serve_policy
```

然后打开游戏，主菜单选择 **3. Watch AI (Hard)**。浏览器会优先连接 `http://127.0.0.1:8765`，连接成功后使用 `trained_models/echo_maze_hard_policy.pt` 自动玩 hard 难度。

如需重新训练：

```bash
python3 -m ai_training.train_policy --episodes 35 --max-steps 650 --epochs 20
python3 -m ai_training.evaluate_policy --episodes 12 --max-steps 900
```

如果本地策略服务没有运行，系统才会退回到 Ollama 提示词决策；Ollama 也不可用时退回规则引擎。

## 系统架构

这个 AI 系统支持本地训练策略服务和本地大模型（如 Neural Chat 7B）两种决策后端。系统包含三个主要模块：

### 1. **llmInterface.js** - LLM 通信层
- 与 Ollama 服务通信
- 发送游戏状态，获取 AI 决策
- 缓存决策以提高性能
- 模型参数：temperature=0.3（降低随机性）

### 2. **aiController.js** - AI 控制器
- 封装 AI 决策逻辑
- 4 种模式：EXPLORE、HUNT、ESCAPE、NAVIGATE_TO_GOAL
- 支持 LLM 和规则引擎两种决策方式
- 自动降级：LLM 不可用时使用规则引擎

### 3. **aiIntegration.js** - 集成工具
- 提供方便的 API 接口
- `window.AISystem` 全局对象访问

## 快速开始

### 启动 Ollama（一次性）

```bash
ollama serve &
```

### 游戏中启用 AI

游戏中有两种方式启用 AI：

#### 方式 1: WATCH 模式（自动启用）
1. 进入游戏主菜单
2. 按 **3** 或点击 "Watch" 按钮
3. AI 会自动启动，使用 LLM 或规则引擎决策

#### 方式 2: 浏览器控制台（手动启用）

```javascript
// 初始化
window.AISystem.initialize();

// 启用 AI（游戏中）
window.AISystem.enablePlayer(game, true);  // true = 使用 LLM

// 禁用 AI
window.AISystem.disablePlayer(game);

// 查看 AI 状态
window.AISystem.printStatus(game);
```

## 游戏规则提示

### 游戏机制
- **移动**: w/a/s/d 或方向键
- **射击**: n 键或 'shoot' 命令
- **Ping**: 空格键，消耗能量 15
- **冲刺(Dash)**: Shift，消耗能量 20-30

### AI 行为

**EXPLORE（探索）**
- 随机移动探索迷宫
- 发现敌人时切换到 HUNT 模式
- 能量低时切换到 ESCAPE 模式

**HUNT（狩猎）**
- 追踪最近的敌人
- 距离足够近时射击
- 敌人远离时回到 EXPLORE

**ESCAPE（逃跑）**
- 远离所有敌人
- 寻找安全地点
- 回复能量到安全值

**NAVIGATE_TO_GOAL（导航）**
- LEVEL 模式专用
- 朝向目标移动
- 途中遭遇敌人时先处理

## 配置调整

### 修改 LLM 参数

编辑 **llmInterface.js** 中的 `getDecision()` 方法：

```javascript
fetch(`${this.ollamaUrl}/api/generate`, {
  // ... 其他参数
  body: JSON.stringify({
    model: this.modelName,
    prompt: prompt,
    stream: false,
    temperature: 0.3,  // 降低 = 更稳定，提高 = 更随机
    top_p: 0.8,        // 控制输出多样性
    num_predict: 100,  // 最大输出长度
  }),
})
```

### 修改 AI 行为参数

编辑 **aiController.js** 中的方法：

- `llmUpdateInterval`: LLM 查询频率（帧数）
- `moveSpeed`: 移动速度（0.28）
- 敌人距离阈值（300, 200, 150 等）

## 故障排查

### ❌ "LLM 未连接"

**原因**: Ollama 服务未运行或模型未加载

**解决**:
```bash
# 启动 Ollama
ollama serve &

# 检查模型
ollama list

# 重新加载模型
ollama pull neural-chat
```

### ❌ AI 不动

**原因**: AI 未启用或规则引擎被触发

**解决**:
```javascript
// 检查状态
window.AISystem.printStatus(game);

// 手动启用
window.AISystem.enablePlayer(game, true);
```

### ❌ AI 很慢

**原因**: LLM 推理耓需要时间

**调整**:
- 降低 `llmUpdateInterval`（查询更频繁）
- 降低 `temperature` 值
- 减少 `num_predict` 值

## 高级功能

### 动态切换决策引擎

```javascript
// 运行时切换到 LLM
game.aiController.setUseLLM(true);

// 切换回规则引擎
game.aiController.setUseLLM(false);
```

### 改变 AI 模式

```javascript
game.aiController.setMode('HUNT');  // 强制狩猎模式
game.aiController.setMode('ESCAPE'); // 强制逃跑模式
```

### 查看缓存信息

```javascript
console.log(llmInterface.requestCache.size);  // 缓存项数
llmInterface.clearCache();  // 清除缓存
```

## 性能优化

| 设置 | 影响 |
|------|------|
| ↑ temperature | 更创意但不稳定 |
| ↓ temperature | 更稳定但单调 |
| ↑ llmUpdateInterval | 查询较少，更快 |
| ↓ llmUpdateInterval | 查询更多，更智能 |
| ↑ cacheTimeout | 决策更快，可能过时 |
| ↓ cacheTimeout | 决策新鲜，查询更多 |

## 下一步改进

- [ ] 添加学习机制（记录成功的决策）
- [ ] 支持多个 LLM 模型切换
- [ ] 录制 AI 的决策日志
- [ ] 添加难度自适应
- [ ] 优化提示词以获得更好决策

---

**注**: 首次运行 LLM 推理可能较慢，之后会由于缓存机制而加速。
