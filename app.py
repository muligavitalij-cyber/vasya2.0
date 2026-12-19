import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="Vasya Backend Proxy", version="2.5.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RETRY_STATUS_CODES = {401, 402, 403, 404, 408, 409, 429, 500, 502, 503, 504}

CLOUDFLARE_MODEL_CATALOG: List[Dict[str, Any]] = [
    {"id": "clef-omni", "provider": "Cloudflare", "task": "text_generation", "multimodal": True},
    {"id": "clef-flash", "provider": "Cloudflare", "task": "text_generation", "multimodal": True},
    {"id": "deepseek-v4.1-flash-1214", "provider": "DeepSeek", "task": "text_generation", "multimodal": True},
    {"id": "deepseek-v4.1-flash-1017", "provider": "DeepSeek", "task": "text_generation", "multimodal": True},
    {"id": "qwen3.8-27b", "provider": "Qwen", "task": "text_generation", "multimodal": True},
    {"id": "glm-5.3", "provider": "Z.ai", "task": "text_generation", "multimodal": False},
    {"id": "gemma-4-26b-a4b-it", "provider": "Google", "task": "text_generation", "multimodal": True},
    {"id": "glm-4.7-flash", "provider": "Z.ai", "task": "text_generation", "multimodal": False},
    {"id": "flux-2-klein-9b", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "flux-2-klein-4b", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "flux-2-dev", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "gpt-oss-20b", "provider": "OpenAI", "task": "text_generation", "multimodal": False},
    {"id": "gpt-oss-120b", "provider": "OpenAI", "task": "text_generation", "multimodal": False},
    {"id": "llama-4-scout-17b-16e-instruct", "provider": "Meta", "task": "text_generation", "multimodal": True},
    {"id": "mistral-small-3.1-24b-instruct", "provider": "Mistral", "task": "text_generation", "multimodal": True},
    {"id": "qwen2.5-coder-32b-instruct", "provider": "Qwen", "task": "text_generation", "multimodal": False},
]

VIDEO_SPACE_CATALOG: List[Dict[str, Any]] = [
    {"id": "Wan-AI/Wan2.1-T2V-1.3B", "name": "Wan 2.1 T2V 1.3B", "type": "space", "status": "running_zero", "task": "text_to_video"},
    {"id": "hugging-apps/SenseNova-Realita-V1.0", "name": "SenseNova-Realita V1.0", "type": "space", "status": "running_zero", "task": "talking_video_speech"},
    {"id": "Doubiiu/ToonCrafter", "name": "ToonCrafter", "type": "space", "status": "running_zero", "task": "cartoon_video"},
    {"id": "multimodalart/Wan-2-2-First-Last-Frame", "name": "Wan 2 2 First Last Frame", "type": "space", "status": "running_zero", "task": "frame_transition"},
    {"id": "xzio79888/Wan2.2-14B-Preview", "name": "Wan2.2 14B Preview", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "Upsampler/LTX-2.5", "name": "LTX 2.5", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "kandinskylab/Kandinsky-6.0-Pro-Distill-5s", "name": "Kandinsky 6.0 Pro Distill 5s", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "wavespeed/Seedance-2.5-I2V", "name": "Seedance 2.5 (image to video)", "type": "space", "status": "running", "task": "image_to_video"},
    {"id": "HikariDawn/CodecOPSD-H3-Image", "name": "CodecOPSD H3 Image", "type": "space", "status": "running_zero", "task": "image_gen"},
    {"id": "X-HighVoltage-X/MiniMax-H3-Pruned-Motion-Enhancer", "name": "MiniMax H3 Pruned + Motion Enhancer", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "shaka556/LTX-2.3-10Eros-Image-to-Video", "name": "LTX 2.3 10Eros Image-to-Video", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "gabrielpor/pi-H3-MysticXXX-MMH3-V5", "name": "pi-H3 MysticXXX_MMH3-V5", "type": "space", "status": "running_zero", "task": "video_gen"},
    {"id": "cxrmoon/H3-Ref2VA", "name": "H3 Ref2VA", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "Simzy/Wan_2.2_I2V_14B_Custom_Lora", "name": "Wan 2.2 I2V 14B Custom Lora", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "Ridinthatjawn/Wan_2.2_I2V_14B_Custom_Lora", "name": "Wan 2.2 I2V 14B Custom Lora (Ridinthatjawn)", "type": "space", "status": "running_zero", "task": "image_to_video"},
]


class ChatMessage(BaseModel):
    role: str
    content: Any


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    model: Optional[str] = None
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 1024
    stream: Optional[bool] = False


class VideoRequest(BaseModel):
    prompt: str
    model: Optional[str] = None
    image: Optional[str] = None
    negative_prompt: Optional[str] = None
    num_inference_steps: Optional[int] = 25
    guidance_scale: Optional[float] = 6.0


def _collect_cohere_keys() -> List[str]:
    keys: List[str] = []
    seen = set()

    def add_key(val: Optional[str]) -> None:
        if not val:
            return
        k = val.strip()
        if k and k not in seen:
            seen.add(k)
            keys.append(k)

    raw_list = os.getenv("COHERE_API_KEYS", "")
    for part in raw_list.split(","):
        add_key(part)

    add_key(os.getenv("COHERE_API_KEY"))

    numbered: List[tuple[int, str]] = []
    for env_name, env_val in os.environ.items():
        if env_name.startswith("COHERE_API_KEY_"):
            suffix = env_name.removeprefix("COHERE_API_KEY_")
            if suffix.isdigit():
                numbered.append((int(suffix), env_val))

    for _, env_val in sorted(numbered, key=lambda x: x[0]):
        add_key(env_val)

    return keys


def build_providers() -> List[Dict[str, str]]:
    providers: List[Dict[str, str]] = []

    cf_model = os.getenv("CLOUDFLARE_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast").strip()
    cohere_model = os.getenv("COHERE_MODEL", "command-a-03-2025").strip()
    openrouter_model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
    nvidia_model = os.getenv("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct").strip()

    raw_cf = os.getenv("CLOUDFLARE_ACCOUNTS", "").strip()
    if raw_cf:
        for idx, pair in enumerate(raw_cf.split(","), start=1):
            if ":" not in pair:
                continue
            acc_id, token = pair.split(":", 1)
            acc_id, token = acc_id.strip(), token.strip()
            if acc_id and token:
                providers.append({
                    "name": f"cloudflare_{idx}",
                    "url": f"https://api.cloudflare.com/client/v4/accounts/{acc_id}/ai/v1/chat/completions",
                    "key": token,
                    "model": os.getenv(f"CLOUDFLARE_MODEL_{idx}", cf_model).strip(),
                })
    elif os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN"):
        providers.append({
            "name": "cloudflare",
            "url": f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/ai/v1/chat/completions",
            "key": os.environ["CLOUDFLARE_API_TOKEN"],
            "model": cf_model,
        })

    for idx, key in enumerate(_collect_cohere_keys(), start=1):
        providers.append({
            "name": f"cohere_{idx}",
            "url": "https://api.cohere.ai/compatibility/v1/chat/completions",
            "key": key,
            "model": os.getenv(f"COHERE_MODEL_{idx}", cohere_model).strip(),
        })

    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if openrouter_key:
        providers.append({
            "name": "openrouter",
            "url": "https://openrouter.ai/api/v1/chat/completions",
            "key": openrouter_key,
            "model": openrouter_model,
        })

    nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if nvidia_key:
        providers.append({
            "name": "nvidia_nim",
            "url": "https://integrate.api.nvidia.com/v1/chat/completions",
            "key": nvidia_key,
            "model": nvidia_model,
        })

    return providers


@app.get("/")
async def index():
    html_path = Path(__file__).resolve().parent / "index.html"
    return FileResponse(html_path, media_type="text/html")


@app.get("/health")
async def health() -> Dict[str, Any]:
    providers = build_providers()
    return {
        "ok": True,
        "providers_count": len(providers),
        "providers": [p["name"] for p in providers],
        "models": {p["name"]: p["model"] for p in providers},
        "video_configured": bool(os.getenv("HF_TOKEN", "").strip()),
        "video_model": (os.getenv("HF_VIDEO_MODEL") or "Wan-AI/Wan2.1-T2V-1.3B").strip(),
        "cloudflare_catalog_count": len(CLOUDFLARE_MODEL_CATALOG),
        "video_catalog_count": len(VIDEO_SPACE_CATALOG),
        "total_catalog_count": len(CLOUDFLARE_MODEL_CATALOG) + len(VIDEO_SPACE_CATALOG),
    }


@app.get("/api/models")
async def list_models(task: Optional[str] = None) -> Dict[str, Any]:
    providers = build_providers()
    cf_models = CLOUDFLARE_MODEL_CATALOG
    video_spaces = VIDEO_SPACE_CATALOG
    if task:
        cf_models = [m for m in cf_models if m["task"] == task]
        video_spaces = [s for s in video_spaces if s["task"] == task]
    return {
        "chat_providers": [
            {"name": p["name"], "model": p["model"]} for p in providers
        ],
        "cloudflare_models": cf_models,
        "video_spaces": video_spaces,
    }


@app.post("/api/chat")
async def chat(request: Request):
    try:
        raw = await request.json()
    except Exception:
        raw = {}

    messages_raw = raw.get("messages")
    if not isinstance(messages_raw, list) or not messages_raw:
        messages_raw = []
        history_raw = raw.get("history")
        if isinstance(history_raw, list):
            for item in history_raw:
                if isinstance(item, dict) and item.get("role"):
                    messages_raw.append({
                        "role": item["role"],
                        "content": item.get("content", ""),
                    })
        msg_text = str(raw.get("message") or "").strip()
        img_data = raw.get("image")
        if img_data and msg_text:
            user_content: Any = [
                {"type": "text", "text": msg_text},
                {"type": "image_url", "image_url": {"url": img_data}},
            ]
        elif img_data:
            user_content = [{"type": "image_url", "image_url": {"url": img_data}}]
        else:
            user_content = msg_text
        if msg_text or img_data:
            messages_raw.append({"role": "user", "content": user_content})

    req = ChatRequest(
        messages=[ChatMessage(role=m.get("role", "user"), content=m.get("content", "")) for m in messages_raw],
        model=raw.get("model"),
        temperature=raw.get("temperature", 0.7),
        max_tokens=raw.get("max_tokens", 1024),
        stream=False,
    )
    providers = build_providers()
    if not providers:
        raise HTTPException(status_code=503, detail="No AI providers configured")

    messages = [{"role": m.role, "content": m.content} for m in req.messages]
    lang = str(raw.get("language") or "auto").strip().lower()
    mode = str(raw.get("model_mode") or "auto").strip().lower()
    sys_parts = []
    if lang == "uk":
        sys_parts.append("Відповідай українською мовою.")
    elif lang in ("en", "pl", "de", "es"):
        lang_names = {"en": "English", "pl": "Polish", "de": "German", "es": "Spanish"}
        sys_parts.append(f"Reply in {lang_names[lang]}.")
    if mode == "study":
        sys_parts.append("Пояснюй крок за кроком, зрозуміло та структуровано.")
    if sys_parts and not any(m.get("role") == "system" for m in messages):
        messages.insert(0, {"role": "system", "content": " ".join(sys_parts)})

    errors: List[Dict[str, Any]] = []
    cf_ids = {m["id"] for m in CLOUDFLARE_MODEL_CATALOG}

    async with httpx.AsyncClient(timeout=18.0) as client:
        for provider in providers:
            headers = {
                "Authorization": f"Bearer {provider['key']}",
                "Content-Type": "application/json",
            }
            if provider["name"] == "openrouter":
                headers["HTTP-Referer"] = os.getenv("APP_URL", "https://vasya2-0.vercel.app")
                headers["X-Title"] = "Vasya AI"

            chosen_model = provider["model"]
            if req.model and provider == providers[0]:
                req_m = str(req.model).strip()
                if provider["name"].startswith("cloudflare") and not req_m.startswith("@cf/") and "/" not in req_m:
                    chosen_model = req_m if req_m in cf_ids else provider["model"]
                else:
                    chosen_model = req_m

            payload = {
                "model": chosen_model,
                "messages": messages,
                "temperature": req.temperature,
                "max_tokens": req.max_tokens,
                "stream": False,
            }

            try:
                resp = await client.post(provider["url"], headers=headers, json=payload)
            except httpx.HTTPError as exc:
                errors.append({"provider": provider["name"], "error": str(exc)})
                continue

            if resp.status_code in RETRY_STATUS_CODES or resp.status_code >= 400:
                errors.append({
                    "provider": provider["name"],
                    "status": resp.status_code,
                    "body": resp.text[:300],
                })
                continue

            try:
                data = resp.json()
            except Exception:
                errors.append({"provider": provider["name"], "status": resp.status_code, "body": resp.text[:300]})
                continue

            if not isinstance(data, dict):
                errors.append({"provider": provider["name"], "status": resp.status_code, "body": "Non-dict JSON"})
                continue

            reply_text = ""
            choices = data.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0] if isinstance(choices[0], dict) else {}
                msg_obj = first.get("message") if isinstance(first.get("message"), dict) else {}
                content = msg_obj.get("content")
                if isinstance(content, str):
                    reply_text = content.strip()
                elif isinstance(content, list):
                    parts = [p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text"]
                    reply_text = "\n".join(t for t in parts if t).strip()
                if not reply_text and isinstance(first.get("text"), str):
                    reply_text = first["text"].strip()

            if not reply_text and isinstance(data.get("result"), dict):
                res_obj = data["result"]
                if isinstance(res_obj.get("response"), str):
                    reply_text = res_obj["response"].strip()

            if not reply_text:
                errors.append({
                    "provider": provider["name"],
                    "status": resp.status_code,
                    "body": "Empty content in response",
                })
                continue

            data["_provider"] = provider["name"]
            data["reply"] = reply_text
            return JSONResponse(content=data)

    raise HTTPException(
        status_code=502,
        detail={"message": "All providers failed", "errors": errors},
    )


@app.post("/api/tts")
async def tts_proxy():
    return JSONResponse(status_code=501, content={"error": "Server TTS not configured"})


SPACE_ENDPOINTS: Dict[str, tuple[str, str]] = {
    "Ridinthatjawn/Wan_2.2_I2V_14B_Custom_Lora": (
        "https://ridinthatjawn-wan-2-2-i2v-14b-custom-lora.hf.space",
        "generate_video",
    ),
    "Wan-AI/Wan2.1-T2V-1.3B": (
        "https://ridinthatjawn-wan-2-2-i2v-14b-custom-lora.hf.space",
        "generate_video",
    ),
}


def _space_base_url(model: str) -> Optional[str]:
    entry = SPACE_ENDPOINTS.get(model)
    if entry:
        return entry[0]
    return None


def _extract_video_url(data: Any) -> Optional[str]:
    if isinstance(data, str) and data.startswith(("http://", "https://")):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("url"), str):
            return data["url"]
        if isinstance(data.get("video"), dict) and isinstance(data["video"].get("url"), str):
            return data["video"]["url"]
    if isinstance(data, list):
        for item in data:
            found = _extract_video_url(item)
            if found:
                return found
    return None


@app.post("/api/video")
async def generate_video(req: VideoRequest):
    import json

    hf_token = os.getenv("HF_TOKEN", "").strip()
    model = (req.model or os.getenv("HF_VIDEO_MODEL") or "Wan-AI/Wan2.1-T2V-1.3B").strip()
    endpoint = SPACE_ENDPOINTS.get(model)
    if not endpoint:
        raise HTTPException(
            status_code=501,
            detail={
                "error": "Video Space endpoint not configured",
                "model": model,
                "hint": "Add a verified (base_url, api_name) entry to SPACE_ENDPOINTS in app.py",
            },
        )
    base_url, api_name = endpoint

    headers = {"Content-Type": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    candidate_urls = [
        f"{base_url}/gradio_api/call/{api_name}",
        f"{base_url}/call/{api_name}",
    ]
    data_items: List[Any] = []
    if req.image:
        data_items.append({"url": req.image} if req.image.startswith(("http://", "https://")) else req.image)
    data_items.append(req.prompt)
    payload = {"data": data_items}

    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, read=120.0)) as client:
        start_resp = None
        submit_url = candidate_urls[0]
        for cand in candidate_urls:
            submit_url = cand
            resp = await client.post(cand, headers=headers, json=payload)
            start_resp = resp
            if resp.status_code < 400:
                break
            if resp.status_code != 404:
                break

        if start_resp is None or start_resp.status_code >= 400:
            raise HTTPException(
                status_code=start_resp.status_code if start_resp else 502,
                detail={
                    "error": f"Gradio Space submit failed (HTTP {start_resp.status_code if start_resp else 502})",
                    "model": model,
                    "url": submit_url,
                    "detail": (start_resp.text[:500] if start_resp else ""),
                },
            )

        event_id = start_resp.json().get("event_id")
        if not event_id:
            raise HTTPException(status_code=502, detail="Gradio Space did not return event_id")

        stream_url = f"{base_url}/gradio_api/call/{api_name}/{event_id}"
        current_event = ""
        final_payload: Any = None

        stream_headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}
        async with client.stream("GET", stream_url, headers=stream_headers) as stream_resp:
            if stream_resp.status_code >= 400:
                body = (await stream_resp.aread()).decode("utf-8", errors="ignore")
                raise HTTPException(status_code=stream_resp.status_code, detail=body[:500])

            async for line in stream_resp.aiter_lines():
                if line.startswith("event:"):
                    current_event = line.removeprefix("event:").strip()
                elif line.startswith("data:"):
                    raw_data = line.removeprefix("data:").strip()
                    if current_event == "error":
                        raise HTTPException(
                            status_code=502,
                            detail={"error": "Gradio Space error", "detail": raw_data[:500]},
                        )
                    if current_event == "complete":
                        try:
                            final_payload = json.loads(raw_data)
                        except Exception:
                            final_payload = raw_data
                        break

        video_url = _extract_video_url(final_payload)
        if not video_url:
            return JSONResponse(content={"model": model, "result": final_payload})

        vid_resp = await client.get(video_url, headers=headers)
        if vid_resp.status_code >= 400:
            return JSONResponse(content={"model": model, "video_url": video_url})

        media_type = vid_resp.headers.get("content-type", "video/mp4")
        return StreamingResponse(
            iter([vid_resp.content]),
            media_type=media_type if media_type.startswith("video/") else "video/mp4",
            headers={"X-Video-Model": model},
        )


@app.post("/api/video/test")
async def test_video(request: Request):
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    prompt = body.get("prompt") or "cinematic drone shot over pine forest at sunset, smooth camera"
    req = VideoRequest(prompt=prompt, model=body.get("model"), image=body.get("image"))
    return await generate_video(req)
