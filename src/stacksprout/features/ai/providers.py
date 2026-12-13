"""Provider presets for the OpenAI-compatible surface.

Almost every hosted and self-hosted model server speaks the same
``/chat/completions`` dialect now, so the module ships one client and a table of
defaults instead of an adapter per vendor. A deployment only has to name the
provider; ``base_url`` overrides the preset when the server lives somewhere unusual.
"""

from __future__ import annotations

from dataclasses import dataclass

from stacksprout.config import LLMModelConfig


@dataclass(frozen=True)
class ProviderPreset:
    key: str
    label: str
    base_url: str
    # Local servers usually need no key and often listen on a private address.
    local: bool = False
    default_model: str = ""


PRESETS: dict[str, ProviderPreset] = {
    "openai_compat": ProviderPreset(
        key="openai_compat",
        label="OpenAI-compatible",
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
    ),
    "deepseek": ProviderPreset(
        key="deepseek",
        label="DeepSeek",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
    ),
    "ollama": ProviderPreset(
        key="ollama",
        label="Ollama (local)",
        base_url="http://127.0.0.1:11434/v1",
        local=True,
        default_model="llama3.2",
    ),
    "vllm": ProviderPreset(
        key="vllm",
        label="vLLM (local)",
        base_url="http://127.0.0.1:8000/v1",
        local=True,
        default_model="",
    ),
}


def preset_for(cfg: LLMModelConfig) -> ProviderPreset | None:
    return PRESETS.get(cfg.provider)


def resolved_base_url(cfg: LLMModelConfig) -> str:
    """Explicit configuration wins over the preset default.

    ``provider: none`` means "no upstream at all" and therefore resolves to an empty
    string even when a stale ``base_url`` is still present in the config file.
    """
    if cfg.provider == "none":
        return ""
    if cfg.base_url and cfg.base_url.strip():
        return cfg.base_url.strip().rstrip("/")
    preset = preset_for(cfg)
    return preset.base_url.rstrip("/") if preset else ""


def resolved_model(cfg: LLMModelConfig) -> str:
    if cfg.provider == "none":
        return ""
    if cfg.default_model.strip():
        return cfg.default_model.strip()
    if cfg.model.strip():
        return cfg.model.strip()
    preset = preset_for(cfg)
    return preset.default_model if preset else ""
