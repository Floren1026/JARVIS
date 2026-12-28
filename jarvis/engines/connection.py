"""Minimal OpenAI compatible connection probe and safe diagnostics."""
import re


class ConnectionIssue(RuntimeError):
    pass


def clean_key(value):
    key = re.sub(r"^Bearer\s+", "", value.strip().strip("'\""), flags=re.I).strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ConnectionIssue("请粘贴完整的 API Key，检查空格、换行或中文符号。")
    return key


def chat_settings(url,model,key):
    from urllib.parse import urlsplit
    url=url.strip().rstrip("/").removesuffix("/chat/completions").rstrip("/")
    try:
        parts=urlsplit(url)
        local=parts.hostname in ("127.0.0.1","localhost","::1")
        if (not parts.hostname or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment or parts.port==0 or re.search(r"[\\\s?#]",url)
                or not url.isascii() or not url.isprintable()
                or not (parts.scheme=="https" or local and parts.scheme=="http")):
            raise ValueError
    except ValueError:
        raise ConnectionIssue("请使用 HTTPS 接口地址，或本机 HTTP 地址，不要包含账号或查询参数。") from None
    model=model.strip()
    if not model or len(model)>180 or not model.isprintable() or model.startswith("sk-"):
        raise ConnectionIssue("请填写模型 ID。")
    return url,model,clean_key(key if key.strip() or not local else "local")


def diagnose(error):
    code = getattr(error, "status_code", None)
    if not code:
        match = re.search(r"\b(400|401|402|403|404|422|429|5\d\d)\b", str(error))
        code = int(match[1]) if match else None
    messages = {400: "请求格式或模型参数被拒绝，请检查模型和接口地址。",
                401: "密钥验证失败，请重新粘贴 API Key。", 402: "账户余额不足。",
                403: "当前账户或网络没有访问权限。", 404: "找不到接口或模型。",
                422: "请求参数不兼容。", 429: "请求过于频繁，请稍后再试。"}
    return (f"HTTP {code} · " + messages.get(code, "服务暂时不可用。")) if code else "无法完成请求，请检查网络、代理和模型设置。"


def direct(url, model, key, text=None, *, name='AI 助手'):
    probe = text is None
    messages = [{"role":"user","content":"Reply OK"}] if probe else [
        {"role":"system","content":f"你是个人 AI 助手，称呼为「{name}」。当前只能文字交流，无法执行操作、联网查天气或添加任务。不要假称已执行。"},
        {"role":"user","content":text}]
    return complete(url,model,key,messages,max_tokens=16 if probe else 1024,timeout=20)


def _stream(client, params, delta, interrupted):
    with client.chat.completions.with_streaming_response.create(stream=True, **params) as response:
        if "application/json" in response.headers.get("content-type",""):
            # Some compatible endpoints ignore stream=True. Do not send a second request.
            choice = response.json()["choices"][0]
            return choice["message"]["content"], choice.get("finish_reason")
        parts, reason = [], None
        for chunk in response.parse():
            if interrupted and interrupted.is_set():
                return "已停止回答。", "stop"
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            reason = choice.finish_reason or reason
            value = choice.delta.content if choice.delta else None
            if isinstance(value,str) and value:
                parts.append(value)
                delta(value)
        if not reason:
            raise ConnectionIssue("回答传输中断，请稍后重试。")
        return "".join(parts), reason


def complete(url,model,key,messages,*,max_tokens,timeout,delta=None,interrupted=None):
    """Text-only completion. No desktop tools or tool dispatch are available."""
    from openai import OpenAI
    try:
        with OpenAI(base_url=url, api_key=clean_key(key), timeout=timeout, max_retries=0) as client:
            opts = {"extra_body":{"thinking":{"type":"disabled"}}} if url.rstrip("/") == "https://api.deepseek.com" else {}
            params = dict(model=model, messages=messages, max_tokens=max_tokens, **opts)
            if delta:
                try:
                    reply, reason = _stream(client, params, delta, interrupted)
                except Exception as exc:
                    if getattr(exc,"status_code",None) not in (400,422) or "stream" not in str(exc).lower():
                        raise
                    delta = None
            if not delta:
                choice = client.chat.completions.create(**params).choices[0]
                reply, reason = choice.message.content, choice.finish_reason
    except ConnectionIssue:
        raise
    except Exception as exc:
        raise ConnectionIssue(diagnose(exc)) from None
    if not isinstance(reply,str) or not reply.strip():
        raise ConnectionIssue("接口已响应，但未返回文本。")
    if reason=="length" and max_tokens>=4096:
        reply+="\n\n本次回复达到长度上限，可继续追问未展开的部分。"
    return reply
