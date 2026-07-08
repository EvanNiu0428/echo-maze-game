/**
 * LLM 接口模块
 * 负责与本地 Ollama 服务通信，获取 AI 决策
 */

class LLMInterface {
  constructor(
    modelName = 'neural-chat',
    ollama_url = 'http://127.0.0.1:11434',
    policy_url = 'http://127.0.0.1:8765'
  ) {
    this.modelName = modelName;
    this.ollamaUrl = ollama_url;
    this.policyUrl = policy_url;
    this.backend = 'none'; // policy | ollama | none
    this.isConnected = false;
    this.requestCache = new Map();
    this.cacheTimeout = 5000; // 缓存 5 秒
  }

  /**
   * 检查 Ollama 连接
   */
  async checkConnection() {
    // Prefer the trained local hard-policy server when it is running.
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 500);
      const response = await fetch(`${this.policyUrl}/health`, { signal: controller.signal });
      clearTimeout(timeout);
      if (response.ok) {
        this.backend = 'policy';
        this.isConnected = true;
        return true;
      }
    } catch (e) {
      // Policy server is optional; fall through to Ollama.
    }

    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 800);
      const response = await fetch(`${this.ollamaUrl}/api/tags`, { signal: controller.signal });
      clearTimeout(timeout);
      this.isConnected = response.ok;
      this.backend = this.isConnected ? 'ollama' : 'none';
      return this.isConnected;
    } catch (e) {
      this.isConnected = false;
      this.backend = 'none';
      console.warn('LLM 连接失败:', e.message);
      return false;
    }
  }

  /**
   * 生成游戏状态的描述文本
   */
  generateGameStatePrompt(gameState) {
    const {
      playerPos,
      playerEnergy,
      enemies,
      bullets,
      pings,
      score,
      mode,
      difficulty,
      gameOver,
      won,
      goalPos,
      cellWalls,
      openDirections,
      shootCooldown,
      dashCooldown,
    } = gameState;

    let prompt = `[游戏规则]
你是 Echo Maze 游戏的 AI 玩家。目标是在迷宫中生存。

[游戏机制]
- 方向移动: w/a/s/d 或 up/down/left/right
- 射击: 'shoot' (冷却时间需要检查)
- Ping 技能: 'ping' (需要能量，揭示周围区域)
- Dash 冲刺: 'dash' (需要能量，快速移动)

[当前游戏状态]
模式: ${mode}
难度: ${difficulty}
玩家位置: (${playerPos[0].toFixed(0)}, ${playerPos[1].toFixed(0)})
玩家能量: ${playerEnergy}%
分数: ${score}
射击冷却: ${shootCooldown || 0}
冲刺冷却: ${dashCooldown || 0}
当前格墙壁[top,right,bottom,left]: ${JSON.stringify(cellWalls || [])}
当前可走方向: ${(openDirections || []).join(', ') || '未知'}
是否游戏结束: ${gameOver}
是否赢了: ${won}

[周围威胁]
敌人数量: ${enemies.length}
${enemies
  .slice(0, 5)
  .map((e, i) => {
    const dist = Math.hypot(
      e.pos[0] - playerPos[0],
      e.pos[1] - playerPos[1]
    );
    return `  敌人 ${i + 1}: 距离 ${dist.toFixed(0)}, 血量 ${e.hp}%`;
  })
  .join('\n')}

[目标]
${mode === 'LEVEL' ? `到达目标位置: (${goalPos[0].toFixed(0)}, ${goalPos[1].toFixed(0)})` : '在 SURVIVAL 模式中尽可能长时间生存'}

[可执行的动作]
- 'up' / 'down' / 'left' / 'right': 移动方向
- 'shoot': 射击最近的敌人
- 'ping': 发送 ping 波揭示周围
- 'dash': 进行冲刺移动
- 'none': 不采取任何行动

根据当前状态，请选择最优的行动。
用以下格式回复（仅返回一个动作）:

ACTION: <动作>
REASONING: <简要解释>`;

    return prompt;
  }

  /**
   * 从 LLM 获取 AI 决策
   */
  async getDecision(gameState) {
    if (!this.isConnected) {
      console.warn('LLM 未连接，使用默认策略');
      return 'none';
    }

    if (this.backend === 'policy') {
      return this.getPolicyDecision(gameState);
    }

    const prompt = this.generateGameStatePrompt(gameState);
    const cacheKey = this.getCacheKey(gameState);

    // 检查缓存
    if (this.requestCache.has(cacheKey)) {
      const cached = this.requestCache.get(cacheKey);
      if (Date.now() - cached.time < this.cacheTimeout) {
        return cached.action;
      }
    }

    try {
      const response = await fetch(`${this.ollamaUrl}/api/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: this.modelName,
          prompt: prompt,
          stream: false,
          temperature: 0.3, // 降低随机性，增加决策的一致性
          top_p: 0.8,
          num_predict: 100, // 限制输出长度
        }),
      });

      if (!response.ok) {
        console.error('LLM 请求失败:', response.status);
        return 'none';
      }

      const data = await response.json();
      const decision = this.parseDecision(data.response);

      // 缓存结果
      this.requestCache.set(cacheKey, {
        action: decision,
        time: Date.now(),
      });

      return decision;
    } catch (e) {
      console.error('LLM 通信错误:', e);
      return 'none';
    }
  }

  /**
   * 从本地训练策略服务获取决策
   */
  async getPolicyDecision(gameState) {
    try {
      const response = await fetch(`${this.policyUrl}/decide`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(gameState),
      });
      if (!response.ok) return 'none';
      const data = await response.json();
      const action = String(data.action || 'none').toLowerCase().trim();
      const validActions = ['up', 'down', 'left', 'right', 'shoot', 'ping', 'dash', 'none'];
      return validActions.includes(action) ? action : 'none';
    } catch (e) {
      console.warn('本地策略服务查询失败:', e.message);
      this.isConnected = false;
      this.backend = 'none';
      return 'none';
    }
  }

  /**
   * 解析 LLM 输出
   */
  parseDecision(response) {
    const actionMatch = response.match(/ACTION:\s*([a-z_]+)/i);
    if (!actionMatch) return 'none';

    const action = actionMatch[1].toLowerCase().trim();
    const validActions = [
      'up',
      'down',
      'left',
      'right',
      'shoot',
      'ping',
      'dash',
      'none',
    ];

    return validActions.includes(action) ? action : 'none';
  }

  /**
   * 生成游戏状态的缓存键
   */
  getCacheKey(gameState) {
    // 简单的缓存键：基于关键状态值
    return `${Math.floor(gameState.playerPos[0] / 50)}-${Math.floor(
      gameState.playerPos[1] / 50
    )}-${gameState.enemies.length}-${Math.floor(gameState.playerEnergy / 10)}-${gameState.shootCooldown || 0}`;
  }

  /**
   * 清除缓存
   */
  clearCache() {
    this.requestCache.clear();
  }

  /**
   * 设置模型参数
   */
  setModelName(name) {
    this.modelName = name;
    this.clearCache();
  }
}

// 全局 LLM 实例
const llmInterface = new LLMInterface();
