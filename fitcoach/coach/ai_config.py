"""AI 配置边界：项目密钥留在服务端，个人配置只属于当前会话。"""
from contextvars import ContextVar
from dataclasses import dataclass, field
import ipaddress
import os
from urllib.parse import urlsplit, urlunsplit


PROVIDERS = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com", "model": "deepseek-flash"},
    "dashscope": {"label": "阿里云百炼 · 千问（北京）", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
    "siliconflow": {"label": "硅基流动（中国）", "base_url": "https://api.siliconflow.cn/v1", "model": "deepseek-ai/DeepSeek-V3.2"},
    "custom": {"label": "自定义 OpenAI 兼容服务", "base_url": "", "model": ""},
}


def validate_config(provider, api_key, base_url, model):
    """返回可以直接展示的错误；错误中从不回显用户输入或密钥。"""
    errors = []
    if provider not in PROVIDERS:
        errors.append("请选择支持的模型服务。")
    if not isinstance(api_key, str) or not api_key.strip():
        errors.append("请填写这个服务的 API Key。")
    elif len(api_key) > 4096 or any(ord(c) < 32 for c in api_key):
        errors.append("API Key 格式不正确，请重新复制。")
    if not isinstance(model, str) or not model.strip():
        errors.append("请填写模型名称。")
    elif len(model) > 200 or any(ord(c) < 32 for c in model):
        errors.append("模型名称格式不正确。")
    try:
        if not isinstance(base_url, str) or any(c.isspace() for c in base_url):
            raise ValueError
        parts = urlsplit(base_url)
        host = (parts.hostname or "").lower()
        # 个人接口是公网 HTTPS 服务，不允许凭证放进 URL 或访问本机服务。
        if parts.scheme != "https" or not host or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError
        if parts.port is not None and not 1 <= parts.port <= 65535:
            raise ValueError
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")) or "." not in host:
            raise ValueError
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError
        if "{" in base_url or "}" in base_url or "\\" in base_url:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("接口地址必须是完整的公网 HTTPS 地址，不能包含账号、查询参数或占位符。")
    return errors


def normalize_base_url(base_url):
    parts = urlsplit(base_url.strip())
    path = parts.path.rstrip("/")
    # 允许从平台复制完整端点，避免重复拼接 /chat/completions。
    if path.endswith("/chat/completions"):
        path = path[:-len("/chat/completions")]
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


@dataclass(frozen=True)
class AIConfig:
    mode: str
    provider: str
    api_key: str = field(default="", repr=False)
    base_url: str = ""
    model: str = ""
    enabled: bool = True

    @property
    def configured(self):
        return not validate_config(self.provider, self.api_key, self.base_url, self.model)

    @property
    def endpoint(self):
        return normalize_base_url(self.base_url) + "/chat/completions"


_active_config = ContextVar("fitcoach_active_ai", default=None)


def project_config():
    """仅服务端调用；不得将其密钥复制到 Streamlit state、导出或界面。"""
    provider = os.getenv("FITCOACH_AI_PROVIDER", "deepseek").strip().lower() or "deepseek"
    preset = PROVIDERS.get(provider, PROVIDERS["custom"])
    key = os.getenv("FITCOACH_AI_API_KEY", "").strip()
    if not key and provider == "deepseek":
        key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    model = os.getenv("FITCOACH_AI_MODEL", "").strip()
    if not model and provider == "deepseek":
        model = os.getenv("DEEPSEEK_MODEL", "").strip()
    return AIConfig("project", provider, key,
                    os.getenv("FITCOACH_AI_BASE_URL", "").strip() or preset["base_url"],
                    model or preset["model"])


def initialize_ai_session(state):
    """只初始化个人字段；旧版显式填写的个人密钥会迁移成 BYOK。"""
    if "ai_mode" not in state:
        state["ai_mode"] = "byok" if state.get("ai_key", "") else "project"
    defaults = {"ai_provider": "deepseek", "ai_key": "", "ai_model": "deepseek-flash",
                "ai_base_url": PROVIDERS["deepseek"]["base_url"]}
    for key, value in defaults.items():
        if key not in state:
            state[key] = value
    state["ai_enabled"] = ai_status(state)["enabled"]


def session_config(state):
    mode = state.get("ai_mode", "project")
    if mode == "project":
        return project_config()
    if mode == "byok":
        provider = state.get("ai_provider", "deepseek")
        return AIConfig("byok", provider, str(state.get("ai_key", "")).strip(),
                        str(state.get("ai_base_url", "")).strip(), str(state.get("ai_model", "")).strip())
    return AIConfig("offline", "deepseek", enabled=False)


def ai_status(state):
    """界面可见的白名单字段，故意不返回密钥和接口 URL。"""
    config = session_config(state)
    enabled = config.enabled and config.configured
    label = {"project": "项目提供的 AI", "byok": "我的 AI", "offline": "本地基础模式"}[config.mode]
    return {"configured": config.configured, "enabled": enabled, "label": label,
            "mode": config.mode, "provider": config.provider, "model": config.model}


def activate_ai_session(state):
    """每次 Streamlit rerun 调用；ContextVar 不与其他用户共享个人密钥。"""
    config = session_config(state)
    state["ai_enabled"] = config.enabled and config.configured
    return _active_config.set(config)


def reset_ai_context(token):
    """测试、脚本或临时覆盖可在 finally 中恢复上下文。"""
    _active_config.reset(token)


def resolve_ai_config(api_key="", model=""):
    active = _active_config.get()
    if active is not None:
        # 一旦会话选择了模式，旧调用参数不能绕过离线模式或借用项目密钥。
        return active
    if api_key:
        preset = PROVIDERS["deepseek"]
        return AIConfig("byok", "deepseek", api_key, preset["base_url"], model or preset["model"])
    return project_config()
