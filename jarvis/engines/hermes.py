import hashlib
import os
import threading
from jarvis.paths import ROOT, DATA, INSTALLED, PROFILE_ROOT
from jarvis.tools.registry import TOOLS

_factory = None
_lock = threading.RLock()


def load_hermes():
    home = (DATA if INSTALLED or DATA!=PROFILE_ROOT else ROOT / ".runtime") / "standalone-hermes"
    home.mkdir(parents=True, exist_ok=True)
    os.environ["HERMES_HOME"] = str(home)
    config = home / "config.yaml"
    if not config.exists():
        config.write_text('tools:\n  tool_search:\n    enabled: "off"\n', encoding="utf8")
    from run_agent import AIAgent
    from tools.registry import registry
    from tools.toolsets import create_custom_toolset
    for name, (desc, props, handler) in TOOLS.items():
        schema = dict(name=name, description=desc, parameters=dict(
            type="object", properties=props, required=list(props), additionalProperties=False))
        registry.register(name, "jarvis", schema, handler)
    create_custom_toolset("jarvis", "JARVIS tools", sorted(TOOLS))
    return AIAgent


def create_agent(url,model,key,policy):
    global _factory
    with _lock:
        if _factory is None:
            _factory = load_hermes()
        from tools.toolsets import create_custom_toolset
        enabled=sorted(policy.tools())
        group="jarvis_"+hashlib.sha256(",".join(enabled).encode()).hexdigest()[:12]
        create_custom_toolset(group,"JARVIS permissions",enabled)
        agent = _factory(model=model, base_url=url, api_key=key,
            provider="deepseek" if url.rstrip("/") == "https://api.deepseek.com" else "custom",
            reasoning_config={"enabled":False} if url.rstrip("/") == "https://api.deepseek.com" else None,
            api_mode="chat_completions", max_iterations=6,
            run_budget_seconds=60, enabled_toolsets=[group], skip_context_files=True,
            skip_memory=True, skip_background_review=True, quiet_mode=True, save_trajectories=False)
        if agent.valid_tool_names != set(enabled):
            raise RuntimeError("Hermes tool list mismatch")
        return agent
