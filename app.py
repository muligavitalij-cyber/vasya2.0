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
    {"id": "clairic", "provider": "Cloudflare", "task": "text_generation", "multimodal": False},
    {"id": "deepseek-v4.1-flash-1214", "provider": "DeepSeek", "task": "text_generation", "multimodal": True},
    {"id": "inkling-2-small", "provider": "Thinking Machines", "task": "text_generation", "multimodal": True},
    {"id": "deepseek-v4.1-flash-1017", "provider": "DeepSeek", "task": "text_generation", "multimodal": True},
    {"id": "phonellm-mini-alpha-2", "provider": "daily-co", "task": "text_generation", "multimodal": False},
    {"id": "embeddinggemma-2", "provider": "Google", "task": "multimodal_embeddings", "multimodal": True},
    {"id": "apertus-v1.5-8b", "provider": "swiss-ai", "task": "text_generation", "multimodal": True},
    {"id": "eurollm-9b-it", "provider": "utter-project", "task": "text_generation", "multimodal": False},
    {"id": "clef", "provider": "Cloudflare", "task": "text_generation", "multimodal": True},
    {"id": "qwen3.8-27b", "provider": "Qwen", "task": "text_generation", "multimodal": True},
    {"id": "glm-5.3", "provider": "Z.ai", "task": "text_generation", "multimodal": False},
    {"id": "moondream3.1-9B-A2B", "provider": "moondream", "task": "image_to_text", "multimodal": True},
    {"id": "gemma-4-26b-a4b-it", "provider": "Google", "task": "text_generation", "multimodal": True},
    {"id": "glm-4.7-flash", "provider": "Z.ai", "task": "text_generation", "multimodal": False},
    {"id": "flux-2-klein-9b", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "flux-2-klein-4b", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "flux-2-dev", "provider": "Black Forest Labs", "task": "text_to_image", "multimodal": False},
    {"id": "aura-2-es", "provider": "Deepgram", "task": "text_to_speech", "multimodal": False},
    {"id": "aura-2-en", "provider": "Deepgram", "task": "text_to_speech", "multimodal": False},
    {"id": "granite-4.0-h-micro", "provider": "IBM", "task": "text_generation", "multimodal": False},
    {"id": "flux", "provider": "Deepgram", "task": "automatic_speech_recognition", "multimodal": False},
    {"id": "plamo-embedding-1b", "provider": "pfnet", "task": "text_embeddings", "multimodal": False},
    {"id": "gemma-sea-lion-v4-27b-it", "provider": "aisingapore", "task": "text_generation", "multimodal": False},
    {"id": "indictrans2-en-indic-1B", "provider": "ai4bharat", "task": "translation", "multimodal": False},
    {"id": "aura-1", "provider": "Deepgram", "task": "text_to_speech", "multimodal": False},
    {"id": "lucid-origin", "provider": "Leonardo", "task": "text_to_image", "multimodal": False},
    {"id": "phoenix-1.0", "provider": "Leonardo", "task": "text_to_image", "multimodal": False},
    {"id": "gpt-oss-20b", "provider": "OpenAI", "task": "text_generation", "multimodal": False},
    {"id": "gpt-oss-120b", "provider": "OpenAI", "task": "text_generation", "multimodal": False},
    {"id": "smart-turn-v2", "provider": "Pipecat", "task": "audio_turn_detection", "multimodal": False},
    {"id": "qwen3-embedding-0.6b", "provider": "Qwen", "task": "text_embeddings", "multimodal": False},
    {"id": "nova-3", "provider": "Deepgram", "task": "automatic_speech_recognition", "multimodal": False},
    {"id": "llama-4-scout-17b-16e-instruct", "provider": "Meta", "task": "text_generation", "multimodal": True},
    {"id": "mistral-small-3.1-24b-instruct", "provider": "Mistral", "task": "text_generation", "multimodal": True},
    {"id": "qwen2.5-coder-32b-instruct", "provider": "Qwen", "task": "text_generation", "multimodal": False},
    {"id": "bge-reranker-base", "provider": "BAAI", "task": "text_classification", "multimodal": False},
    {"id": "llama-guard-3-8b", "provider": "Meta", "task": "text_generation", "multimodal": False},
    {"id": "bge-m3", "provider": "BAAI", "task": "text_embeddings", "multimodal": False},
    {"id": "whisper-large-v3-turbo", "provider": "OpenAI", "task": "automatic_speech_recognition", "multimodal": False},
    {"id": "mistral-7b-instruct-v0.2-lora", "provider": "Mistral", "task": "text_generation", "multimodal": False},
    {"id": "bge-large-en-v1.5", "provider": "BAAI", "task": "text_embeddings", "multimodal": False},
    {"id": "bge-small-en-v1.5", "provider": "BAAI", "task": "text_embeddings", "multimodal": False},
    {"id": "bge-base-en-v1.5", "provider": "BAAI", "task": "text_embeddings", "multimodal": False},
    {"id": "distilbert-sst-2-int8", "provider": "Hugging Face", "task": "text_classification", "multimodal": False},
    {"id": "m2m100-1.2b", "provider": "Meta", "task": "translation", "multimodal": False},
    {"id": "resnet-50", "provider": "Microsoft", "task": "image_classification", "multimodal": False},
    {"id": "whisper", "provider": "OpenAI", "task": "automatic_speech_recognition", "multimodal": False},
]

VIDEO_SPACE_CATALOG: List[Dict[str, Any]] = [
    {"id": "hugging-apps/SenseNova-Realita-V1.0", "name": "SenseNova-Realita V1.0", "type": "space", "status": "running_zero", "task": "talking_video_speech"},
    {"id": "PaigVan/MiniMax-H3-Character-Swap-LoRA", "name": "MiniMax-H3 Character Swap LoRA", "type": "space", "status": "running_zero", "task": "character_swap"},
    {"id": "Doubiiu/ToonCrafter", "name": "ToonCrafter", "type": "space", "status": "running_zero", "task": "cartoon_video"},
    {"id": "multimodalart/Wan-2-2-First-Last-Frame", "name": "Wan 2 2 First Last Frame", "type": "space", "status": "running_zero", "task": "frame_transition"},
    {"id": "KlingTeam/Live-Portrait", "name": "Live Portrait", "type": "space", "status": "paused", "task": "portrait_motion"},
    {"id": "xzio79888/Wan2.2-14B-Preview", "name": "Wan2.2 14B Preview", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "ehui-lab/Wan2.2-14B-Preview", "name": "Wan2.2 14B Preview (ehui-lab)", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "Rchoks/Wan2.2-14B-Preview", "name": "Wan2.2 14B Preview (Rchoks)", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "Simzy/Wan2.2-14B-Fast-Preview-Extend", "name": "Wan2.2 14B Fast Preview + Extend", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "hugging-apps/Loxi-Edit", "name": "Loxi-Edit", "type": "space", "status": "running_zero", "task": "video_edit"},
    {"id": "vml12/H3-MiniMax-Studio-Pro", "name": "H3 - MiniMax Studio Pro", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "fahim250/ZeeFlix-Cloud-Video-Converter", "name": "ZeeFlix Cloud Video Converter", "type": "space", "status": "running", "task": "video_convert"},
    {"id": "ramu23/MiniMax-H3-I2V-R2V", "name": "MiniMax-H3 I2V / R2V", "type": "space", "status": "runtime_error", "task": "video_audio"},
    {"id": "gkemp181/Fetch-Reinforcement-Learning-Project", "name": "Fetch-Reinforcement Learning Project", "type": "space", "status": "build_error", "task": "rl"},
    {"id": "vinthony/SadTalker", "name": "SadTalker", "type": "space", "status": "build_error", "task": "talking_head"},
    {"id": "Wan-AI/Wan2.1", "name": "Wan2.1", "type": "space", "status": "runtime_error", "task": "text_image_to_video"},
    {"id": "zcxu-eric/MagicAnimate", "name": "MagicAnimate", "type": "space", "status": "runtime_error", "task": "motion_video"},
    {"id": "Starboy9776/PornFlux-I2V", "name": "PornFlux I2V", "type": "space", "status": "running", "task": "nsfw_i2v"},
    {"id": "OpenKing/Wan2.2-Video-Generation", "name": "Wan2.2 Video Generation", "type": "space", "status": "running", "task": "text_image_to_video"},
    {"id": "Upsampler/LTX-2.5", "name": "LTX 2.5", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "SubZero-06/NSFW2Vid-Converter-Wizardry", "name": "NSFW2Vid Converter Wizardry", "type": "space", "status": "running", "task": "nsfw_i2v"},
    {"id": "akshat2512/MiniMax-H3", "name": "MiniMax H3", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "kandinskylab/Kandinsky-6.0-Pro-Distill-5s", "name": "Kandinsky 6.0 Pro Distill 5s", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "wavespeed/Seedance-2.5-I2V", "name": "Seedance 2.5 (image to video)", "type": "space", "status": "running", "task": "image_to_video"},
    {"id": "FANZ-AI-Studio-WAN2.2-I2V-LIGHTNING", "name": "FANZ AI Studio - WAN2.2 I2V LIGHTNING", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "amisima1/MiniMax-H3-Turbo-FlashGen", "name": "MiniMax H3 Turbo / FlashGen 4-Step / P-H3 Studio", "type": "space", "status": "running_zero", "task": "video_audio"},
    {"id": "hamuz/ObsSplat", "name": "ObsSplat", "type": "space", "status": "running_zero", "task": "upscale_interpolate"},
    {"id": "alexnasa/Wan2.2-Animate-Local", "name": "Wan2.2 Animate [Local]", "type": "space", "status": "running_zero", "task": "video_edit"},
    {"id": "HikariDawn/CodecOPSD-H3-Image", "name": "CodecOPSD H3 Image", "type": "space", "status": "running_zero", "task": "image_gen"},
    {"id": "X-HighVoltage-X/MiniMax-H3-Pruned-Motion-Enhancer", "name": "MiniMax H3 Pruned + Motion Enhancer", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "shaka556/LTX-2.3-10Eros-Image-to-Video", "name": "LTX 2.3 10Eros Image-to-Video", "type": "space", "status": "running_zero", "task": "image_to_video"},
    {"id": "gabrielpor/pi-H3-MysticXXX-MMH3-V5", "name": "pi-H3 MysticXXX_MMH3-V5", "type": "space", "status": "running_zero", "task": "video_gen"},
    {"id": "cxrmoon/H3-Ref2VA", "name": "H3 Ref2VA", "type": "space", "status": "running_zero", "task": "video_audio"},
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

    async with httpx.AsyncClient(timeout=45.0) as client:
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


@app.post("/api/video")
async def generate_video(req: VideoRequest):
    hf_token = os.getenv("HF_TOKEN", "").strip()
    if not hf_token:
        raise HTTPException(status_code=503, detail="HF_TOKEN is not configured")

    model = (req.model or os.getenv("HF_VIDEO_MODEL") or "Wan-AI/Wan2.1-T2V-1.3B").strip()
    url = f"https://router.huggingface.co/hf-inference/models/{model}"

    parameters: Dict[str, Any] = {}
    if req.negative_prompt:
        parameters["negative_prompt"] = req.negative_prompt
    if req.num_inference_steps:
        parameters["num_inference_steps"] = req.num_inference_steps
    if req.guidance_scale is not None:
        parameters["guidance_scale"] = req.guidance_scale

    payload: Dict[str, Any] = {"inputs": req.prompt}
    if parameters:
        payload["parameters"] = parameters

    headers = {
        "Authorization": f"Bearer {hf_token}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(url, headers=headers, json=payload)

    if resp.status_code == 503:
        return JSONResponse(
            status_code=503,
            content={"error": "Model is loading or busy on Hugging Face", "detail": resp.text[:500]},
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=resp.status_code,
            detail={"error": "Hugging Face video request failed", "detail": resp.text[:500]},
        )

    content_type = resp.headers.get("content-type", "video/mp4")
    if "application/json" in content_type:
        return JSONResponse(content=resp.json())

    return StreamingResponse(
        iter([resp.content]),
        media_type=content_type if content_type.startswith("video/") else "video/mp4",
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
    req = VideoRequest(prompt=prompt, model=body.get("model"))
    return await generate_video(req)
