/**
 * AI 自动跑功能控制器
 * 负责AI自动导航、躲避、射击等高级逻辑
 * 集成本地大模型进行决策
 */

class AIController {
  constructor() {
    this.enabled = false;
    this.useLLM = false; // 是否使用大模型决策
    this.llmReady = false;
    this.mode = 'EXPLORE'; // EXPLORE | HUNT | ESCAPE | NAVIGATE_TO_GOAL
    this.targetPos = null;
    this.pathUpdateTimer = 0;
    this.decisionCooldown = 0;
    this.actionQueue = []; // 缓冲 LLM 的决策
    this.llmUpdateInterval = 8; // 每 8 帧查询一次本地策略/LLM
    this.frameCount = 0;
    this.llmPending = false;
    this.lastLLMAction = null;
    
    // 初始化 LLM
    this.initLLM();
  }

  /**
   * 初始化 LLM 连接
   */
  async initLLM() {
    if (typeof llmInterface !== 'undefined') {
      const connected = await llmInterface.checkConnection();
      if (connected) {
        this.llmReady = true;
        console.log(`✓ AI 决策后端已连接 (${llmInterface.backend})`);
      } else {
        this.llmReady = false;
        this.useLLM = false;
        console.warn('✗ LLM 连接失败，AI 将使用规则引擎决策');
      }
    }
  }

  /**
   * 启用/禁用 LLM 模式
   */
  setUseLLM(use) {
    if (!this.llmReady && use) {
      console.warn('LLM 未就绪，无法启用');
      return false;
    }
    this.useLLM = use;
    return true;
  }

  /**
   * 获取 LLM 是否就绪
   */
  isLLMReady() {
    return this.llmReady;
  }

  /**
   * 启用/禁用 AI 自动跑
   */
  setEnabled(enabled) {
    this.enabled = enabled;
    if (!enabled) {
      this.mode = 'EXPLORE';
      this.targetPos = null;
    }
  }

  /**
   * 获取当前 AI 模式
   */
  getMode() {
    return this.mode;
  }

  /**
   * 设置 AI 模式
   */
  setMode(mode) {
    this.mode = mode;
  }

  /**
   * 主决策函数 - 返回应该执行的动作
   */
  decide(game) {
    if (!this.enabled) return null;

    this.frameCount++;

    // 如果启用了本地策略/LLM，优先使用它，并在两次响应之间保持移动方向。
    if (this.useLLM && this.llmReady) {
      if (
        !this.llmPending &&
        (this.frameCount % this.llmUpdateInterval === 0 || this.actionQueue.length === 0)
      ) {
        this.queryLLM(game);
      }
      if (this.actionQueue.length > 0) {
        const action = this.actionQueue.shift();
        this.lastLLMAction = ['up', 'down', 'left', 'right'].includes(action) ? action : null;
        return action;
      }
      if (this.lastLLMAction) return this.lastLLMAction;
      return null;
    }

    // 回退到规则引擎
    if (this.decisionCooldown > 0) {
      this.decisionCooldown--;
      return null;
    }

    this.decisionCooldown = 5;

    // 根据当前模式决定行动
    switch (this.mode) {
      case 'EXPLORE':
        return this.decideExplore(game);
      case 'HUNT':
        return this.decideHunt(game);
      case 'ESCAPE':
        return this.decideEscape(game);
      case 'NAVIGATE_TO_GOAL':
        return this.decideNavigateToGoal(game);
      default:
        return this.decideExplore(game);
    }
  }

  /**
   * 从 LLM 查询决策
   */
  async queryLLM(game) {
    if (this.llmPending) return;
    this.llmPending = true;
    const gameState = this.buildGameState(game);

    try {
      const action = await llmInterface.getDecision(gameState);
      if (action && action !== 'none') {
        this.actionQueue.push(action);
      }
    } catch (e) {
      console.warn('LLM 查询失败:', e);
    } finally {
      if (!llmInterface.isConnected) {
        this.llmReady = false;
        this.useLLM = false;
        this.lastLLMAction = null;
      }
      this.llmPending = false;
    }
  }

  /**
   * 构造本地策略和提示词共用的结构化状态
   */
  buildGameState(game) {
    const cellSize = 80;
    const chunkSize = 10;
    const gx = Math.floor(game.playerPos[0] / cellSize);
    const gy = Math.floor(game.playerPos[1] / cellSize);
    const lx = ((gx % chunkSize) + chunkSize) % chunkSize;
    const ly = ((gy % chunkSize) + chunkSize) % chunkSize;
    const chunk = game.getChunk(gx, gy);
    const cell = chunk.cells[`${lx},${ly}`] || { walls: [false, false, false, false] };
    const dirNames = ['up', 'right', 'down', 'left'];
    const enemies = game.enemies
      .map(e => {
        const dx = e.pos[0] - game.playerPos[0];
        const dy = e.pos[1] - game.playerPos[1];
        return {
          pos: [...e.pos],
          rel: [dx, dy],
          dist: Math.hypot(dx, dy),
          hp: Math.round(e.hp),
          speed: e.speed,
        };
      })
      .sort((a, b) => a.dist - b.dist)
      .slice(0, 8);

    return {
      playerPos: [...game.playerPos],
      playerVel: [...game.playerVel],
      playerEnergy: Math.round(game.energy),
      lastMoveDir: [...game.lastMoveDir],
      shootCooldown: game.shootCooldown,
      dashCooldown: game.dashCooldown,
      cell: {
        x: gx,
        y: gy,
        fracX: (game.playerPos[0] - gx * cellSize) / cellSize,
        fracY: (game.playerPos[1] - gy * cellSize) / cellSize,
      },
      cellWalls: [...cell.walls],
      openDirections: dirNames.filter((_, index) => !cell.walls[index]),
      nearbyItems: this.getNearbyItems(game),
      enemies,
      bullets: game.bullets.length,
      pings: game.pings.length,
      score: game.score,
      mode: game.mode,
      difficulty: game.difficulty,
      gameOver: game.gameOver,
      won: game.won,
      goalPos: game.goalPos ? [...game.goalPos] : null,
    };
  }

  /**
   * 从已生成 chunk 中收集附近能量点
   */
  getNearbyItems(game) {
    const cellSize = 80;
    const chunkSize = 10;
    const items = [];
    Object.values(game.chunks || {}).forEach(chunk => {
      (chunk.items || []).forEach(item => {
        const x = (chunk.cx * chunkSize + item.pos[0]) * cellSize + cellSize / 2;
        const y = (chunk.cy * chunkSize + item.pos[1]) * cellSize + cellSize / 2;
        const dx = x - game.playerPos[0];
        const dy = y - game.playerPos[1];
        const dist = Math.hypot(dx, dy);
        if (dist <= 1200) items.push({ rel: [dx, dy], dist });
      });
    });
    return items.sort((a, b) => a.dist - b.dist).slice(0, 6);
  }

  /**
   * 探索模式：随机移动，寻找敌人或目标
   */
  decideExplore(game) {
    // 如果有敌人且距离近，切换到狩猎模式
    if (game.enemies.length > 0) {
      const nearest = this.findNearestEnemy(game);
      if (nearest && nearest.dist < 300) {
        this.mode = 'HUNT';
        return 'moveCloser';
      }
    }

    // 如果能量低，切换到逃跑模式
    if (game.energy < 30) {
      this.mode = 'ESCAPE';
      return 'moveToSafety';
    }

    // 如果在 LEVEL 模式，导航到目标
    if (game.mode === 'LEVEL') {
      this.mode = 'NAVIGATE_TO_GOAL';
      return this.decideNavigateToGoal(game);
    }

    // 随机移动
    return ['up', 'down', 'left', 'right'][Math.floor(Math.random() * 4)];
  }

  /**
   * 狩猎模式：追踪并射击敌人
   */
  decideHunt(game) {
    const nearest = this.findNearestEnemy(game);

    if (!nearest || nearest.dist > 500) {
      this.mode = 'EXPLORE';
      return this.decideExplore(game);
    }

    // 如果距离足够近且能量充足，射击
    if (nearest.dist < 200 && game.shootCooldown <= 0 && game.energy > 20) {
      return 'shoot';
    }

    // 靠近敌人
    return 'moveCloser';
  }

  /**
   * 逃跑模式：远离敌人，恢复能量
   */
  decideEscape(game) {
    if (game.energy > 70) {
      this.mode = 'EXPLORE';
      return this.decideExplore(game);
    }

    // 远离敌人
    if (game.enemies.length > 0) {
      return 'moveAwayFromEnemy';
    }

    // 寻找能量物品
    if (game.energy < 50) {
      return 'searchForItems';
    }

    return ['up', 'down', 'left', 'right'][Math.floor(Math.random() * 4)];
  }

  /**
   * 导航到目标模式（LEVEL 模式专用）
   */
  decideNavigateToGoal(game) {
    if (!game.goalPos) return 'up';

    const dx = game.goalPos[0] - game.playerPos[0];
    const dy = game.goalPos[1] - game.playerPos[1];
    const dist = Math.hypot(dx, dy);

    // 距离目标太远，逃离敌人优先
    if (dist > 300 && game.enemies.length > 0) {
      const nearest = this.findNearestEnemy(game);
      if (nearest && nearest.dist < 150) {
        this.mode = 'ESCAPE';
        return 'moveAwayFromEnemy';
      }
    }

    // 靠近目标，但如果敌人太近就射击
    if (game.enemies.length > 0) {
      const nearest = this.findNearestEnemy(game);
      if (nearest && nearest.dist < 200 && game.shootCooldown <= 0) {
        return 'shoot';
      }
    }

    return 'moveToGoal';
  }

  /**
   * 找最近的敌人
   */
  findNearestEnemy(game) {
    if (!game.enemies.length) return null;

    let nearest = null;
    let minDist = Infinity;

    game.enemies.forEach(e => {
      const dist = Math.hypot(
        e.pos[0] - game.playerPos[0],
        e.pos[1] - game.playerPos[1]
      );
      if (dist < minDist) {
        minDist = dist;
        nearest = { enemy: e, dist };
      }
    });

    return nearest;
  }

  /**
   * 应用 AI 决定到游戏状态
   */
  applyAction(game, action) {
    const moveSpeed = 0.28;

    switch (action) {
      case 'up':
      case 'w':
        game.playerVel[1] -= moveSpeed;
        break;
      case 'down':
      case 's':
        game.playerVel[1] += moveSpeed;
        break;
      case 'left':
      case 'a':
        game.playerVel[0] -= moveSpeed;
        break;
      case 'right':
      case 'd':
        game.playerVel[0] += moveSpeed;
        break;
      case 'moveCloser':
        this.moveTowards(game, this.findNearestEnemy(game)?.enemy?.pos);
        break;
      case 'moveAwayFromEnemy':
        this.moveAwayFrom(game, this.findNearestEnemy(game)?.enemy?.pos);
        break;
      case 'moveToGoal':
        this.moveTowards(game, game.goalPos);
        break;
      case 'moveToSafety':
        this.moveToSafety(game);
        break;
      case 'searchForItems':
        this.searchForItems(game);
        break;
      case 'shoot':
        if (game.shootCooldown <= 0) {
          game.shoot();
        }
        break;
      case 'ping':
        if (game.energy >= 15) {
          game.emitPing();
          game.energy -= 15;
        }
        break;
      case 'dash':
        {
          const cost = game.isGod && game.isGod() ? 0 : game.getConfig().dashCost;
          if (game.dashCooldown <= 0 && game.energy >= cost) {
            game.dash(cost, game.lastMoveDir);
          }
        }
        break;
    }
  }

  /**
   * 移动向目标位置
   */
  moveTowards(game, targetPos) {
    if (!targetPos) return;
    const dx = targetPos[0] - game.playerPos[0];
    const dy = targetPos[1] - game.playerPos[1];
    const dist = Math.hypot(dx, dy);
    if (dist > 0) {
      const moveSpeed = 0.28;
      game.playerVel[0] += (dx / dist) * moveSpeed;
      game.playerVel[1] += (dy / dist) * moveSpeed;
    }
  }

  /**
   * 远离目标位置
   */
  moveAwayFrom(game, targetPos) {
    if (!targetPos) return;
    const dx = game.playerPos[0] - targetPos[0];
    const dy = game.playerPos[1] - targetPos[1];
    const dist = Math.hypot(dx, dy);
    if (dist > 0) {
      const moveSpeed = 0.28;
      game.playerVel[0] += (dx / dist) * moveSpeed;
      game.playerVel[1] += (dy / dist) * moveSpeed;
    }
  }

  /**
   * 移动到安全地点（远离所有敌人）
   */
  moveToSafety(game) {
    if (game.enemies.length === 0) return;

    let safestPos = [...game.playerPos];
    let maxDist = 0;

    // 尝试找到距离所有敌人最远的方向
    const directions = [
      { dx: 0, dy: -1 },
      { dx: 1, dy: 0 },
      { dx: 0, dy: 1 },
      { dx: -1, dy: 0 },
    ];

    directions.forEach(dir => {
      const testPos = [
        game.playerPos[0] + dir.dx * 100,
        game.playerPos[1] + dir.dy * 100,
      ];
      let minEnemyDist = Infinity;
      game.enemies.forEach(e => {
        const dist = Math.hypot(
          e.pos[0] - testPos[0],
          e.pos[1] - testPos[1]
        );
        minEnemyDist = Math.min(minEnemyDist, dist);
      });
      if (minEnemyDist > maxDist) {
        maxDist = minEnemyDist;
        safestPos = testPos;
      }
    });

    this.moveTowards(game, safestPos);
  }

  /**
   * 搜索能量物品
   */
  searchForItems(game) {
    // TODO: 实现寻找物品的逻辑
    // 当前随机移动
    const directions = [
      { dx: 0, dy: -1 },
      { dx: 1, dy: 0 },
      { dx: 0, dy: 1 },
      { dx: -1, dy: 0 },
    ];
    const dir = directions[Math.floor(Math.random() * directions.length)];
    const moveSpeed = 0.28;
    game.playerVel[0] += dir.dx * moveSpeed;
    game.playerVel[1] += dir.dy * moveSpeed;
  }
}
