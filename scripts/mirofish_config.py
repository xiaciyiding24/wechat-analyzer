"""
配置管理（遗留 MiroFish 通道兼容模块，v6.1.0 修复）

统一从 .env 加载可选环境变量；python-dotenv 为可选依赖（缺失时静默降级，
不再让导入本模块直接崩溃）。运行产物一律落在 core.data_paths.resolve_data_dir()
下，避免向技能包内写入 uploads/ 等二进制或用户数据。
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv 是可选依赖
    def load_dotenv(*args, **kwargs):
        return False

try:
    from core.data_paths import resolve_data_dir
    _RUNTIME_ROOT = resolve_data_dir()
except ImportError:  # pragma: no cover
    import tempfile
    _RUNTIME_ROOT = Path(tempfile.gettempdir()) / "wechat-analyzer"

# 加载项目根目录的 .env 文件（存在才加载，不覆盖已显式设置的环境变量）
project_root_env = os.path.join(os.path.dirname(__file__), '..', '.env')
if os.path.isfile(project_root_env):
    load_dotenv(project_root_env, override=True)
else:
    load_dotenv(override=True)


class Config:
    """配置类（当前仅作兼容保留，实际配置由项目 config.json 统一管理）"""

    # JSON配置 - 禁用ASCII转义，让中文直接显示
    JSON_AS_ASCII = False

    # 运行时上传目录：v6.1.0 补齐此前未定义的 UPLOAD_FOLDER，并移出技能包
    UPLOAD_FOLDER = os.path.join(str(_RUNTIME_ROOT), 'uploads')

    # LLM配置（统一使用OpenAI格式）
    LLM_API_KEY = os.environ.get('LLM_API_KEY') or os.environ.get('DEEPSEEK_API_KEY')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://api.deepseek.com')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'deepseek-chat')

    # Zep配置
    ZEP_API_KEY = os.environ.get('ZEP_API_KEY')

    # 文本处理配置
    DEFAULT_CHUNK_SIZE = 500
    DEFAULT_CHUNK_OVERLAP = 50

    # OASIS模拟配置
    OASIS_DEFAULT_MAX_ROUNDS = int(os.environ.get('OASIS_DEFAULT_MAX_ROUNDS', '10'))
    OASIS_SIMULATION_DATA_DIR = os.path.join(UPLOAD_FOLDER, 'simulations')

    # OASIS平台可用动作配置
    OASIS_TWITTER_ACTIONS = [
        'CREATE_POST', 'LIKE_POST', 'REPOST', 'FOLLOW', 'DO_NOTHING', 'QUOTE_POST'
    ]
    OASIS_REDDIT_ACTIONS = [
        'CREATE_POST', 'LIKE_POST', 'DISLIKE_POST', 'CREATE_COMMENT',
        'LIKE_COMMENT', 'DISLIKE_COMMENT', 'SEARCH_POSTS', 'SEARCH_USER',
        'TREND', 'REFRESH', 'DO_NOTHING', 'FOLLOW', 'MUTE'
    ]

    @classmethod
    def validate(cls) -> list[str]:
        """验证必要配置"""
        errors: list[str] = []
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY / DEEPSEEK_API_KEY 未配置")
        return errors
