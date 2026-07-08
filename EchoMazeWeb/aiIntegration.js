/**
 * AI 集成脚本
 * 在 game.js 启动时初始化 AI 系统
 */

// 初始化 AI 系统
function initializeAISystem() {
  console.log('🤖 初始化 AI 系统...');

  // 检查必要的全局对象
  if (typeof llmInterface === 'undefined') {
    console.error('✗ llmInterface 未加载');
    return false;
  }

  if (typeof AIController === 'undefined') {
    console.error('✗ AIController 未加载');
    return false;
  }

  console.log('✓ AI 系统已初始化');
  return true;
}

/**
 * 启用 AI 玩家
 * 在游戏中使用
 */
function enableAIPlayer(game, useLLM = false) {
  // 创建 AI 控制器实例（如果还没有）
  if (!game.aiController) {
    game.aiController = new AIController();
  }

  game.aiController.enabled = true;

  // 尝试启用 LLM
  if (useLLM && game.aiController.isLLMReady()) {
    game.aiController.setUseLLM(true);
    console.log('✓ AI 已启用 LLM 大模型决策');
  } else if (useLLM) {
    console.warn('⚠ LLM 未就绪，使用规则引擎决策');
    game.aiController.setUseLLM(false);
  }

  console.log(`✓ AI 玩家已启用 (LLM=${game.aiController.useLLM})`);
}

/**
 * 禁用 AI 玩家
 */
function disableAIPlayer(game) {
  if (game.aiController) {
    game.aiController.enabled = false;
    console.log('✓ AI 玩家已禁用');
  }
}

/**
 * 获取 AI 状态信息
 */
function getAIStatus(game) {
  if (!game.aiController) {
    return '未初始化';
  }

  return {
    enabled: game.aiController.enabled,
    useLLM: game.aiController.useLLM,
    llmReady: game.aiController.llmReady,
    mode: game.aiController.mode,
    actionQueueLength: game.aiController.actionQueue.length,
  };
}

/**
 * 在控制台打印 AI 状态
 */
function printAIStatus(game) {
  const status = getAIStatus(game);
  console.table(status);
}

// 导出到全局作用域
window.AISystem = {
  initialize: initializeAISystem,
  enablePlayer: enableAIPlayer,
  disablePlayer: disableAIPlayer,
  getStatus: getAIStatus,
  printStatus: printAIStatus,
};

console.log('AI 集成脚本已加载。使用 window.AISystem 访问功能。');
