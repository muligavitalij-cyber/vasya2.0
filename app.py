import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="Vasya Backend Proxy", version="2.6.2")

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
    {
        "id": "Upsampler/LTX-2.5",
        "name": "LTX 2.5 (Audio + Video)",
        "type": "space",
        "status": "running_zero",
        "task": "video_audio",
        "has_audio": True,
        "space_url": os.getenv("LTX_VIDEO_SPACE_URL", "https://upsampler-ltx-2-5.hf.space"),
    },
    {
        "id": "kandinskylab/Kandinsky-6.0-Pro-Distill-5s",
        "name": "Kandinsky 6.0 Pro Distill 5s (Audio)",
        "type": "space",
        "status": "running_zero",
        "task": "video_audio",
        "has_audio": True,
        "space_url": os.getenv("KANDINSKY_VIDEO_SPACE_URL", "https://kandinskylab-kandinsky-6-0-pro-distill-5s.hf.space"),
    },
    {
        "id": "Ridinthatjawn/Wan_2.2_I2V_14B_Custom_Lora",
        "name": "Wan 2.2 I2V 14B Lightning",
        "type": "space",
        "status": "running_zero",
        "task": "image_to_video",
        "has_audio": False,
        "space_url": os.getenv("WAN_SPACE_URL", "https://ridinthatjawn-wan-2-2-i2v-14b-custom-lora.hf.space"),
    },

    {
        "id": "Tune-A-Video-library/redshift-man-skiing",
        "name": "redshift-man-skiing",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://tune-a-video-library-redshift-man-skiing.hf.space"),
    },
    {
        "id": "ali-vilab/text-to-video-ms-1.7b",
        "name": "text-to-video-ms-1.7b",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ali-vilab-text-to-video-ms-1-7b.hf.space"),
    },
    {
        "id": "ali-vilab/text-to-video-ms-1.7b-legacy",
        "name": "text-to-video-ms-1.7b-legacy",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ali-vilab-text-to-video-ms-1-7b-legacy.hf.space"),
    },
    {
        "id": "PAIR/text2video-zero-controlnet-canny-gta5",
        "name": "text2video-zero-controlnet-canny-gta5",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pair-text2video-zero-controlnet-canny-gta5.hf.space"),
    },
    {
        "id": "PAIR/text2video-zero-controlnet-canny-anime",
        "name": "text2video-zero-controlnet-canny-anime",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pair-text2video-zero-controlnet-canny-anime.hf.space"),
    },
    {
        "id": "PAIR/text2video-zero-controlnet-canny-arcane",
        "name": "text2video-zero-controlnet-canny-arcane",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pair-text2video-zero-controlnet-canny-arcane.hf.space"),
    },
    {
        "id": "PAIR/text2video-zero-controlnet-canny-avatar",
        "name": "text2video-zero-controlnet-canny-avatar",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pair-text2video-zero-controlnet-canny-avatar.hf.space"),
    },
    {
        "id": "camenduru/text2-video-zero",
        "name": "text2-video-zero",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://camenduru-text2-video-zero.hf.space"),
    },
    {
        "id": "provin/test",
        "name": "test",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://provin-test.hf.space"),
    },
    {
        "id": "YueMafighting/FollowYourPose_v1",
        "name": "FollowYourPose_v1",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://yuemafighting-followyourpose-v1.hf.space"),
    },
    {
        "id": "Searchium-ai/clip4clip-webvid150k",
        "name": "clip4clip-webvid150k",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://searchium-ai-clip4clip-webvid150k.hf.space"),
    },
    {
        "id": "strangeman3107/animov-0.1.1",
        "name": "animov-0.1.1",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://strangeman3107-animov-0-1-1.hf.space"),
    },
    {
        "id": "ImRma/Brucelee",
        "name": "Brucelee",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://imrma-brucelee.hf.space"),
    },
    {
        "id": "Hooman66/Unicorn",
        "name": "Unicorn",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://hooman66-unicorn.hf.space"),
    },
    {
        "id": "TempoFunk/makeavid-sd-jax",
        "name": "makeavid-sd-jax",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://tempofunk-makeavid-sd-jax.hf.space"),
    },
    {
        "id": "Saeidfabd/Trade",
        "name": "Trade",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://saeidfabd-trade.hf.space"),
    },
    {
        "id": "duncan93/video",
        "name": "video",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://duncan93-video.hf.space"),
    },
    {
        "id": "strangeman3107/animov-512x",
        "name": "animov-512x",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://strangeman3107-animov-512x.hf.space"),
    },
    {
        "id": "puffy310/TempoModelCard",
        "name": "TempoModelCard",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://puffy310-tempomodelcard.hf.space"),
    },
    {
        "id": "vdo/animov-512x",
        "name": "animov-512x",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vdo-animov-512x.hf.space"),
    },
    {
        "id": "vdo/animov-0.1.1",
        "name": "animov-0.1.1",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vdo-animov-0-1-1.hf.space"),
    },
    {
        "id": "vdo/text-to-video-ms-1.7b",
        "name": "text-to-video-ms-1.7b",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vdo-text-to-video-ms-1-7b.hf.space"),
    },
    {
        "id": "ddrfan/floweR",
        "name": "floweR",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ddrfan-flower.hf.space"),
    },
    {
        "id": "Vibek/Op",
        "name": "Op",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vibek-op.hf.space"),
    },
    {
        "id": "OpenVDN/vdn-minimax-h3",
        "name": "vdn-minimax-h3",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://openvdn-vdn-minimax-h3.hf.space"),
    },
    {
        "id": "FastVideo/FastVideo-FastH3-8-Step-V2",
        "name": "FastVideo-FastH3-8-Step-V2",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://fastvideo-fastvideo-fasth3-8-step-v2.hf.space"),
    },
    {
        "id": "vpakarinen/natural-face-speech-h3-lora",
        "name": "natural-face-speech-h3-lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vpakarinen-natural-face-speech-h3-lora.hf.space"),
    },
    {
        "id": "vpakarinen/asr-whisper-audio-h3-lora",
        "name": "asr-whisper-audio-h3-lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vpakarinen-asr-whisper-audio-h3-lora.hf.space"),
    },
    {
        "id": "alibabagroup/SparkWan2.1-T2V-1.3B-480P-0.90Sparsity",
        "name": "SparkWan2.1-T2V-1.3B-480P-0.90Sparsity",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://alibabagroup-sparkwan2-1-t2v-1-3b-480p-0-90sparsity.hf.space"),
    },
    {
        "id": "pdmd2026/pdmd_4NFE_lora",
        "name": "pdmd_4NFE_lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pdmd2026-pdmd-4nfe-lora.hf.space"),
    },
    {
        "id": "Kokosowek/MiniMax-H3-Turbo-Lora-ComfyUI",
        "name": "MiniMax-H3-Turbo-Lora-ComfyUI",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://kokosowek-minimax-h3-turbo-lora-comfyui.hf.space"),
    },
    {
        "id": "Veda-Sparse/Minimax-H3-R2VA-Veda-Preview",
        "name": "Minimax-H3-R2VA-Veda-Preview",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://veda-sparse-minimax-h3-r2va-veda-preview.hf.space"),
    },
    {
        "id": "jameriles/LTX-2.5-22B-Distilled-Hybrid-W4A8-INT8-ConvRot",
        "name": "LTX-2.5-22B-Distilled-Hybrid-W4A8-INT8-ConvRot",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://jameriles-ltx-2-5-22b-distilled-hybrid-w4a8-int8-convrot.hf.space"),
    },
    {
        "id": "t8star/Kandinsky-Comfy",
        "name": "Kandinsky-Comfy",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://t8star-kandinsky-comfy.hf.space"),
    },
    {
        "id": "NoiseToNova/MiniMax-H3-PDD-LoRA",
        "name": "MiniMax-H3-PDD-LoRA",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://noisetonova-minimax-h3-pdd-lora.hf.space"),
    },
    {
        "id": "Imagineer13/H3-Anti-Burn-LoRA",
        "name": "H3-Anti-Burn-LoRA",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://imagineer13-h3-anti-burn-lora.hf.space"),
    },
    {
        "id": "cokeadrink/minimax-h3-int8-base-ref2va",
        "name": "minimax-h3-int8-base-ref2va",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://cokeadrink-minimax-h3-int8-base-ref2va.hf.space"),
    },
    {
        "id": "PatiPix/FastWan2.2-TI2V-5B-GGUF",
        "name": "FastWan2.2-TI2V-5B-GGUF",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://patipix-fastwan2-2-ti2v-5b-gguf.hf.space"),
    },
    {
        "id": "VVladTech/Kandinsky-6.0-Lite-distill-5s-MLX",
        "name": "Kandinsky-6.0-Lite-distill-5s-MLX",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vvladtech-kandinsky-6-0-lite-distill-5s-mlx.hf.space"),
    },
    {
        "id": "Spectrallic/MiniMax-H3-DMAD-int8-convrot",
        "name": "MiniMax-H3-DMAD-int8-convrot",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://spectrallic-minimax-h3-dmad-int8-convrot.hf.space"),
    },
    {
        "id": "Spectrallic/MiniMax-H3-LightX2V-int8-convrot",
        "name": "MiniMax-H3-LightX2V-int8-convrot",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://spectrallic-minimax-h3-lightx2v-int8-convrot.hf.space"),
    },
    {
        "id": "anyze/wan2.1-anime-lora",
        "name": "wan2.1-anime-lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://anyze-wan2-1-anime-lora.hf.space"),
    },
    {
        "id": "StillDeadcode/minimax-h3-i8",
        "name": "minimax-h3-i8",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://stilldeadcode-minimax-h3-i8.hf.space"),
    },
    {
        "id": "StillDeadcode/radiance-ltx-2.5-distilled-iq8r",
        "name": "radiance-ltx-2.5-distilled-iq8r",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://stilldeadcode-radiance-ltx-2-5-distilled-iq8r.hf.space"),
    },
    {
        "id": "Roblox/PixVid",
        "name": "PixVid",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://roblox-pixvid.hf.space"),
    },
    {
        "id": "ReDiverse/ReDiverse-MiniMax-H3",
        "name": "ReDiverse-MiniMax-H3",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://rediverse-rediverse-minimax-h3.hf.space"),
    },
    {
        "id": "nynxz/MiniMax-H3-Experiments",
        "name": "MiniMax-H3-Experiments",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://nynxz-minimax-h3-experiments.hf.space"),
    },
    {
        "id": "FastVideo/FastMetal-5B-QAD",
        "name": "FastMetal-5B-QAD",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://fastvideo-fastmetal-5b-qad.hf.space"),
    },
    {
        "id": "realrebelai/LTX-2.5_GGUFs",
        "name": "LTX-2.5_GGUFs",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://realrebelai-ltx-2-5-ggufs.hf.space"),
    },
    {
        "id": "Winnougan/ltx-2.5-w4a8-convrot-int4-convrot-Winnougan-Blessing",
        "name": "ltx-2.5-w4a8-convrot-int4-convrot-Winnougan-Blessing",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://winnougan-ltx-2-5-w4a8-convrot-int4-convrot-winnougan-blessing.hf.space"),
    },
    {
        "id": "SearchingMan/MiniMax-H3-Text-Encoders",
        "name": "MiniMax-H3-Text-Encoders",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://searchingman-minimax-h3-text-encoders.hf.space"),
    },
    {
        "id": "mvp-lab/MiniMax-H3-RAVEN-Streaming-LoRA",
        "name": "MiniMax-H3-RAVEN-Streaming-LoRA",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://mvp-lab-minimax-h3-raven-streaming-lora.hf.space"),
    },
    {
        "id": "misstoyou/ClipProj-MiniMax-H3",
        "name": "ClipProj-MiniMax-H3",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://misstoyou-clipproj-minimax-h3.hf.space"),
    },
    {
        "id": "alibaba-pai/MiniMax-H3-Fun-Controlnet-Union",
        "name": "MiniMax-H3-Fun-Controlnet-Union",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://alibaba-pai-minimax-h3-fun-controlnet-union.hf.space"),
    },
    {
        "id": "ChrisColeTech/LTX-2.5-uncensored-v1.1-FP8",
        "name": "LTX-2.5-uncensored-v1.1-FP8",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://chriscoletech-ltx-2-5-uncensored-v1-1-fp8.hf.space"),
    },
    {
        "id": "TenStrip/MMH3_Sulphur3Eros_Loras-MLP-energy-patches",
        "name": "MMH3_Sulphur3Eros_Loras-MLP-energy-patches",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://tenstrip-mmh3-sulphur3eros-loras-mlp-energy-patches.hf.space"),
    },
    {
        "id": "ali-vilab/modelscope-damo-text-to-video-synthesis",
        "name": "modelscope-damo-text-to-video-synthesis",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ali-vilab-modelscope-damo-text-to-video-synthesis.hf.space"),
    },
    {
        "id": "nagayama0706/video_generation_model",
        "name": "video_generation_model",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://nagayama0706-video-generation-model.hf.space"),
    },
    {
        "id": "motexture/caT-text-to-video-2.3b",
        "name": "caT-text-to-video-2.3b",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://motexture-cat-text-to-video-2-3b.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.1-T2V-14B",
        "name": "Wan2.1-T2V-14B",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-1-t2v-14b.hf.space"),
    },
    {
        "id": "alibaba-pai/Wan2.1-Fun-1.3B-InP",
        "name": "Wan2.1-Fun-1.3B-InP",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://alibaba-pai-wan2-1-fun-1-3b-inp.hf.space"),
    },
    {
        "id": "Cseti/ltxv-13b-shinkai-anime-style-lora-v1",
        "name": "ltxv-13b-shinkai-anime-style-lora-v1",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://cseti-ltxv-13b-shinkai-anime-style-lora-v1.hf.space"),
    },
    {
        "id": "QuantStack/Wan2.1_14B_VACE-GGUF",
        "name": "Wan2.1_14B_VACE-GGUF",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://quantstack-wan2-1-14b-vace-gguf.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.2-T2V-A14B-Diffusers",
        "name": "Wan2.2-T2V-A14B-Diffusers",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-2-t2v-a14b-diffusers.hf.space"),
    },
    {
        "id": "QuantStack/Wan2.2-TI2V-5B-GGUF",
        "name": "Wan2.2-TI2V-5B-GGUF",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://quantstack-wan2-2-ti2v-5b-gguf.hf.space"),
    },
    {
        "id": "QuantStack/Wan2.2-T2V-A14B-GGUF",
        "name": "Wan2.2-T2V-A14B-GGUF",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://quantstack-wan2-2-t2v-a14b-gguf.hf.space"),
    },
    {
        "id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "name": "Wan2.2-VACE-Fun-A14B",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://alibaba-pai-wan2-2-vace-fun-a14b.hf.space"),
    },
    {
        "id": "wangkanai/wan22-vae",
        "name": "wan22-vae",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wangkanai-wan22-vae.hf.space"),
    },
    {
        "id": "meituan-longcat/LongCat-Video",
        "name": "LongCat-Video",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://meituan-longcat-longcat-video.hf.space"),
    },
    {
        "id": "charlesw09/CLEAR-mask-free-video-subtitle-removal-CogvideoX",
        "name": "CLEAR-mask-free-video-subtitle-removal-CogvideoX",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://charlesw09-clear-mask-free-video-subtitle-removal-cogvideox.hf.space"),
    },
    {
        "id": "TheBurgstall/LTX-2.3-skin-hair",
        "name": "LTX-2.3-skin-hair",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://theburgstall-ltx-2-3-skin-hair.hf.space"),
    },
    {
        "id": "vrgamedevgirl84/LTX_2.3_Pixar_Toon_Style_LoRa",
        "name": "LTX_2.3_Pixar_Toon_Style_LoRa",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vrgamedevgirl84-ltx-2-3-pixar-toon-style-lora.hf.space"),
    },
    {
        "id": "yunfengWu/ViBe",
        "name": "ViBe",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://yunfengwu-vibe.hf.space"),
    },
    {
        "id": "LaMelza/LTX-Best-Face-ID",
        "name": "LTX-Best-Face-ID",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://lamelza-ltx-best-face-id.hf.space"),
    },
    {
        "id": "PocketAiHub/HunyuanVideo-1.5-Distilled-MLX",
        "name": "HunyuanVideo-1.5-Distilled-MLX",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://pocketaihub-hunyuanvideo-1-5-distilled-mlx.hf.space"),
    },
    {
        "id": "unsloth/Wan2.2-TI2V-5B-GGUF",
        "name": "Wan2.2-TI2V-5B-GGUF",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://unsloth-wan2-2-ti2v-5b-gguf.hf.space"),
    },
    {
        "id": "wanvideo/wan-3-0-video",
        "name": "wan-3-0-video",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wanvideo-wan-3-0-video.hf.space"),
    },
    {
        "id": "apple/FastFrames-S",
        "name": "FastFrames-S",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://apple-fastframes-s.hf.space"),
    },
    {
        "id": "H3-Tiny/MiniMax-H3-Tiny-ComfyUI",
        "name": "MiniMax-H3-Tiny-ComfyUI",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://h3-tiny-minimax-h3-tiny-comfyui.hf.space"),
    },
    {
        "id": "nvidia/MiniMax-H3-NVFP4",
        "name": "MiniMax-H3-NVFP4",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://nvidia-minimax-h3-nvfp4.hf.space"),
    },
    {
        "id": "Sapiensinteticos/Smart-Glasses-POV-H3-LoRA",
        "name": "Smart-Glasses-POV-H3-LoRA",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://sapiensinteticos-smart-glasses-pov-h3-lora.hf.space"),
    },
    {
        "id": "KalponicStudio/Choloman-MiniMax-H3-Ojon",
        "name": "Choloman-MiniMax-H3-Ojon",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://kalponicstudio-choloman-minimax-h3-ojon.hf.space"),
    },
    {
        "id": "Jellyman1234/sexgod-ltx-2.3-female-nudity",
        "name": "sexgod-ltx-2.3-female-nudity",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://jellyman1234-sexgod-ltx-2-3-female-nudity.hf.space"),
    },
    {
        "id": "Hearmeman/minimax-h3-loras",
        "name": "minimax-h3-loras",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://hearmeman-minimax-h3-loras.hf.space"),
    },
    {
        "id": "Roblox/mpeg-diffusion",
        "name": "mpeg-diffusion",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://roblox-mpeg-diffusion.hf.space"),
    },
    {
        "id": "ZhengmingYu/DMAD",
        "name": "DMAD",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://zhengmingyu-dmad.hf.space"),
    },
    {
        "id": "IFM/FastPAN2",
        "name": "FastPAN2",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ifm-fastpan2.hf.space"),
    },
    {
        "id": "Efficient-Large-Model/SANA-Video_2.5",
        "name": "SANA-Video_2.5",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://efficient-large-model-sana-video-2-5.hf.space"),
    },
    {
        "id": "OliviaRossi/Minimax-H3-Hybrid-DMAD-PDMD",
        "name": "Minimax-H3-Hybrid-DMAD-PDMD",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://oliviarossi-minimax-h3-hybrid-dmad-pdmd.hf.space"),
    },
    {
        "id": "apple/FastFrames-L",
        "name": "FastFrames-L",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://apple-fastframes-l.hf.space"),
    },
    {
        "id": "zai-org/CogVideoX-5b",
        "name": "CogVideoX-5b",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://zai-org-cogvideox-5b.hf.space"),
    },
    {
        "id": "smhfacct/Minimax-H3-fl2va-ref2va-hybrid-models",
        "name": "Minimax-H3-fl2va-ref2va-hybrid-models",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://smhfacct-minimax-h3-fl2va-ref2va-hybrid-models.hf.space"),
    },
    {
        "id": "alibaba-pai/MiniMax-H3-Fun-Controlnet-Union-2.0",
        "name": "MiniMax-H3-Fun-Controlnet-Union-2.0",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://alibaba-pai-minimax-h3-fun-controlnet-union-2-0.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
        "name": "Wan2.1-T2V-1.3B-Diffusers",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-1-t2v-1-3b-diffusers.hf.space"),
    },
    {
        "id": "larryvrh/MiniMax-H3-Turbo-Lora",
        "name": "MiniMax-H3-Turbo-Lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://larryvrh-minimax-h3-turbo-lora.hf.space"),
    },
    {
        "id": "Jojocodex/minimax-h3-Camera-Motion-lora",
        "name": "minimax-h3-Camera-Motion-lora",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://jojocodex-minimax-h3-camera-motion-lora.hf.space"),
    },
    {
        "id": "Agnes-AI/Agnes-Video-H3-MoE",
        "name": "Agnes-Video-H3-MoE",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://agnes-ai-agnes-video-h3-moe.hf.space"),
    },
    {
        "id": "shawks19/DECODE",
        "name": "DECODE",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://shawks19-decode.hf.space"),
    },
    {
        "id": "kingcanglong/Novel2Drama-NVIDIA-Infra",
        "name": "Novel2Drama-NVIDIA-Infra",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://kingcanglong-novel2drama-nvidia-infra.hf.space"),
    },
    {
        "id": "zai-org/CogVideoX-2b",
        "name": "CogVideoX-2b",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://zai-org-cogvideox-2b.hf.space"),
    },
    {
        "id": "tencent/HunyuanVideo",
        "name": "HunyuanVideo",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://tencent-hunyuanvideo.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        "name": "Wan2.2-TI2V-5B-Diffusers",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-2-ti2v-5b-diffusers.hf.space"),
    },
    {
        "id": "vrgamedevgirl84/LTX_2.3_90s_Animation_Style_LoRa",
        "name": "LTX_2.3_90s_Animation_Style_LoRa",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://vrgamedevgirl84-ltx-2-3-90s-animation-style-lora.hf.space"),
    },
    {
        "id": "Qualcomm-AI-Research/mobilewan",
        "name": "mobilewan",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://qualcomm-ai-research-mobilewan.hf.space"),
    },
    {
        "id": "drbaph/MiniMax-H3-Turbo-Lora-ComfyUI",
        "name": "MiniMax-H3-Turbo-Lora-ComfyUI",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://drbaph-minimax-h3-turbo-lora-comfyui.hf.space"),
    },
    {
        "id": "joeygambino/MiniMax-H3-x-z-Image-native",
        "name": "MiniMax-H3-x-z-Image-native",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://joeygambino-minimax-h3-x-z-image-native.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.2-TI2V-5B",
        "name": "Wan2.2-TI2V-5B",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-2-ti2v-5b.hf.space"),
    },
    {
        "id": "Relic-Studios/DWD-UltraFrame",
        "name": "DWD-UltraFrame",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://relic-studios-dwd-ultraframe.hf.space"),
    },
    {
        "id": "Lightricks/LTX-2.5-Diffusers",
        "name": "LTX-2.5-Diffusers",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://lightricks-ltx-2-5-diffusers.hf.space"),
    },
    {
        "id": "IHaBiS/MiniMax-H3-FITQ",
        "name": "MiniMax-H3-FITQ",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://ihabis-minimax-h3-fitq.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.1-T2V-1.3B",
        "name": "Wan2.1-T2V-1.3B",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-1-t2v-1-3b.hf.space"),
    },
    {
        "id": "Wan-AI/Wan2.2-T2V-A14B",
        "name": "Wan2.2-T2V-A14B",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://wan-ai-wan2-2-t2v-a14b.hf.space"),
    },
    {
        "id": "tencent/HunyuanVideo-1.5",
        "name": "HunyuanVideo-1.5",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://tencent-hunyuanvideo-1-5.hf.space"),
    },
    {
        "id": "SulphurAI/Sulphur-2-base",
        "name": "Sulphur-2-base",
        "type": "space",
        "status": "catalog_only",
        "task": "text_to_video",
        "has_audio": False,
        "space_url": os.getenv("VIDEO_SPACE_URL", "https://sulphurai-sulphur-2-base.hf.space"),
    },
]

WAN_SPACE_MODEL = "Ridinthatjawn/Wan_2.2_I2V_14B_Custom_Lora"
WAN_SPACE_URL = os.getenv("WAN_SPACE_URL", "https://ridinthatjawn-wan-2-2-i2v-14b-custom-lora.hf.space")
AUDIO_VIDEO_DEFAULT_MODEL = "Upsampler/LTX-2.5"


def _resolve_video_space(model_id: Optional[str], with_audio: bool = True) -> tuple[str, str, bool]:
    if model_id:
        for item in VIDEO_SPACE_CATALOG:
            if item["id"] == model_id:
                return item["id"], item["space_url"], bool(item.get("has_audio"))
    if with_audio:
        audio_item = VIDEO_SPACE_CATALOG[0]
        return audio_item["id"], audio_item["space_url"], True
    return WAN_SPACE_MODEL, WAN_SPACE_URL, False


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
    num_inference_steps: Optional[int] = 6
    guidance_scale: Optional[float] = 1.0
    duration_seconds: Optional[float] = 4.0
    fps: Optional[int] = None
    with_audio: Optional[bool] = True


HF_TEXT_MODEL_CATALOG: List[Dict[str, Any]] = [
    {"id": "google/gemma-4-31B-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-31B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-26B-A4B-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-26B-A4B-it-qat-q4_0-gguf", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-12B-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-12B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-12b-it-qat-q4_0-gguf", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-E4B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-4-E2B-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/gemma-3-4b-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "google/functiongemma-270m-it", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "google/cellgemma-e4b", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "litert-community/gemma-4-E4B-it-litert-lm", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "litert-community/Gemma3-1B-IT", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "unsloth/gemma-4-26B-A4B-it-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "HauhauCS/Gemma4-26B-A4B-QAT-Uncensored-HauhauCS-Balanced-MTP", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "deepseek-ai/DeepSeek-V4.1-Flash", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "deepseek-ai/DeepSeek-V4.1-Flash-1017", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "deepseek-ai/DeepSeek-V4.1-Flash-1214", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "deepseek-ai/DeepSeek-V4-Flash", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "deepseek-ai/DeepSeek-V4-Pro", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "deepseek-ai/DeepSeek-V4-Pro-Base", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "Qwen/Qwen4-35B-A3B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen4-35B-A3B-FP8", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.8-27B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.8-Flash-Next", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.6-35B-A3B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.5-9B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.5-4B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3.5-2.5B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3-Coder-30B-A3B-Instruct", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "Qwen/Qwen3-VL-8B-Instruct", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Qwen/Qwen3-4B-Instruct-2507", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "mistralai/Mistral-Small-4-119B-2603", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "mistralai/NemoChonk-Nano-95B-A7B-Preview", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "mistralai/NemoChonk-Flash-422B-A24B-Preview", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "zai-org/GLM-5.3", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "zai-org/GLM-5.3-Flash", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "moonshotai/Kimi-K3", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "moonshotai/Kimi-K3.1-Pro", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "PrimeIntellect/INTELLECT-4", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "Amazon-FMR/Ergo", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "Cloudflare/clef", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Cloudflare/clef-2", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "perplexity-ai/hydra-1-flash", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "openai/gpt-oss-120b", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "openai/gpt-oss-20b", "provider": "Hugging Face", "task": "code", "multimodal": False},
    {"id": "meta-llama/Meta-Llama-3-8B", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "meta-llama/Meta-Llama-3-8B-Instruct", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "meta-llama/Llama-3.1-8B-Instruct", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "meta-llama/Llama-3.2-3B-Instruct", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "meta-llama/Llama-3.2-1B-Instruct", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "inclusionAI/LingSante-3.1-flash", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "inclusionAI/Ling-3.2-flash", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "meta-models/Muse-Spark-Open-816B-A42B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "meta-models/Muse-Glimmer-1.5-30B", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "openbmb/MiniCPM5-15B-A2.5B", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "ServiceNow-AI/Apriel-Agent-26B-A4B-Preview", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "dphn/Dolphin-Mistral-24B-Venice-Edition", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "allenai/Olmo-Research-Preview-72B-A4B-Base", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "LiquidAI/LFM3-Omni-2B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "LiquidAI/LFM3-1.7B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "LiquidAI/d1-omni-600M", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "XHToken/Spark-X2.6-4B", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "nvidia/Qwen4-35B-A3B-NVFP4", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "unsloth/Qwen4-35B-A3B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "unsloth/DeepSeek-V4.1-Flash-1214-GGUF", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "unsloth/Qwen3.8-27B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "unsloth/Qwen3.8-Flash-Next-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "huihui-ai/Huihy-Qwen3.8-Flash-Next-abliterated-v2-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "huihui-ai/Huihythos-9B-Claude-Mythos-5-1M-abliterated-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "OBLITERATUS/Qwen3.8-27B-OBLITERATED", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "dealagnai/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "AtomicChat/DeepSeek-V4.1-Flash-1017-Uncensored-GSQ-RCO-GGUF", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "Shockem/Qwen4-35B-A3B-Uncensored-NVFP4-Basalt", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "localhost-pl/Bocian-35B-A3B", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "merve/DeepSeek-V4.1-Flash-1214-GGUF", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "ggml-org/Muse-Glimmer-1.5-30B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "huihui-ai/Huihui-Qwythos-9B-Claude-Mythos-5-1M-abliterated-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "huihui-ai/Huihui-Qwen3.8-Flash-Next-abliterated-v2-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "benthecarman/Qwen4-35B-A3B-uncensored", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Abiray/Qwen4-35B-A3B-GSQ-RCO-Uncensored-abliterated-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "DavidAU/Qwen4-35B-A3B-Heavy-Deckard-UNCENSORED-Turbo-Brilliance-2.0-200x", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "Jiunsong/SuperQwen4-35B-GGUF", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "alesha-pro/Muse-Glimmer-1.5-30B-Uncensored-Strata", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "openai-community/gpt2", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "aradhye/duplex-qwen3-4b", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "LibertAIDAI/DeepSeek-V4.1-Flash-1214-NVFP4", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "Pearcenator/DeepSeek-V4.1-Flash-1214-YOCO-RCO-IQR-V4-RAD", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "TensorFold/DeepSeek-V4.1-Flash-1214-TFQ-Micro-1.00bpw", "provider": "Hugging Face", "task": "code", "multimodal": True},
    {"id": "bottlecapai/ThinkingCap-Qwen4-35B-A3B-Basalt", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "RTorney/NemoChonk-Flash-422B-A24B-Strata-Q148", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
    {"id": "nvidia/Kimodo-SOMA-RP-v1.2", "provider": "Hugging Face", "task": "text_generation", "multimodal": False},
    {"id": "jesdga/Qwen3.8-27B-Basalt", "provider": "Hugging Face", "task": "text_generation", "multimodal": True},
]

def _collect_hf_tokens() -> List[str]:
    keys: List[str] = []
    seen = set()

    def add_key(val: Optional[str]) -> None:
        if not val:
            return
        k = val.strip()
        if k and k not in seen:
            seen.add(k)
            keys.append(k)

    for idx in range(1, 6):
        add_key(os.getenv(f"HF_TOKEN_{idx}"))
    add_key(os.getenv("HF_TOKEN"))
    return keys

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


def _collect_gemini_keys() -> List[str]:
    keys: List[str] = []
    seen = set()

    def add_key(val: Optional[str]) -> None:
        if not val:
            return
        k = val.strip()
        if k and k not in seen:
            seen.add(k)
            keys.append(k)

    raw_list = os.getenv("GEMINI_API_KEYS", "")
    for part in raw_list.split(","):
        add_key(part)

    add_key(os.getenv("GEMINI_API_KEY"))

    numbered: List[tuple[int, str]] = []
    for env_name, env_val in os.environ.items():
        if env_name.startswith("GEMINI_API_KEY_"):
            suffix = env_name.removeprefix("GEMINI_API_KEY_")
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

    gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    for idx, key in enumerate(_collect_gemini_keys(), start=1):
        providers.append({
            "name": f"gemini_{idx}",
            "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            "key": key,
            "model": os.getenv(f"GEMINI_MODEL_{idx}", gemini_model).strip(),
        })

    hf_default_model = os.getenv("HF_MODEL", "google/gemma-4-31B-it").strip()
    for idx, token in enumerate(_collect_hf_tokens(), start=1):
        providers.append({
            "name": f"huggingface_{idx}",
            "url": "https://router.huggingface.co/v1/chat/completions",
            "key": token,
            "model": os.getenv(f"HF_MODEL_{idx}", hf_default_model).strip(),
        })

    return providers


@app.get("/")
async def index():
    html_path = Path(__file__).resolve().parent / "index.html"
    return FileResponse(html_path, media_type="text/html")


@app.get("/vasia.image.js")
async def vasia_image_module():
    js_path = Path(__file__).resolve().parent / "vasia.image.js"
    if not js_path.exists():
        raise HTTPException(status_code=404, detail="vasia.image.js not found")
    return FileResponse(
        js_path,
        media_type="application/javascript; charset=utf-8",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/health")
async def health() -> Dict[str, Any]:
    providers = build_providers()
    return {
        "ok": True,
        "providers_count": len(providers),
        "providers": [p["name"] for p in providers],
        "models": {p["name"]: p["model"] for p in providers},
        "video_configured": bool(os.getenv("HF_TOKEN", "").strip() or os.getenv("VIDEO_API_URL", "").strip()),
        "external_video_api_configured": bool(os.getenv("VIDEO_API_URL", "").strip()),
        "video_model": AUDIO_VIDEO_DEFAULT_MODEL,
        "video_audio_enabled": True,
        "media_search_configured": {
            "unsplash": bool(os.getenv("UNSPLASH_ACCESS_KEY", "").strip()),
            "pixabay": bool(os.getenv("PIXABAY_API_KEY", "").strip()),
            "wikimedia": True,
        },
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
    hf_models = [m for m in HF_TEXT_MODEL_CATALOG if "medgemma" not in m["id"].lower()]
    if task:
        hf_models = [m for m in hf_models if m["task"] == task]
    return {
        "chat_providers": [
            {"name": p["name"], "model": p["model"]} for p in providers
        ],
        "cloudflare_models": cf_models,
        "hf_text_models": hf_models,
        "video_spaces": video_spaces,
    }


@app.post("/api/media/search")
async def media_search(request: Request):
    try:
        raw = await request.json()
    except Exception:
        raw = {}

    queries = raw.get("queries") or []
    if isinstance(queries, str):
        queries = [queries]
    queries = [str(q).strip() for q in queries if str(q).strip()][:3]
    if not queries:
        return {"photos": [], "sources": []}

    kind = str(raw.get("kind") or "scene").strip().lower()
    if kind in ("edit", "recolor", "anime", "pixel"):
        return {"photos": [], "sources": [], "skipped": kind}

    unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip()
    photos: List[Dict[str, Any]] = []
    seen_urls = set()
    sources = set()

    def add_photo(url: str, source: str, query: str) -> None:
        if not url or url in seen_urls:
            return
        seen_urls.add(url)
        photos.append({"image_url": url, "source": source, "query": query})
        sources.add(source)

    async with httpx.AsyncClient(timeout=12.0) as client:
        for q in queries:
            if unsplash_key:
                try:
                    r = await client.get(
                        "https://api.unsplash.com/search/photos",
                        params={"query": q, "per_page": 3, "orientation": "landscape"},
                        headers={"Authorization": f"Client-ID {unsplash_key}"},
                    )
                    if r.status_code == 200:
                        for item in (r.json().get("results") or []):
                            urls = item.get("urls") or {}
                            url = urls.get("regular") or urls.get("full") or ""
                            if url and (item.get("width") or 0) >= 600:
                                add_photo(url, "unsplash", q)
                except Exception:
                    pass

            if pixabay_key:
                try:
                    r = await client.get(
                        "https://pixabay.com/api/",
                        params={
                            "key": pixabay_key,
                            "q": q,
                            "image_type": "photo",
                            "per_page": 3,
                            "safesearch": "true",
                        },
                    )
                    if r.status_code == 200:
                        for item in (r.json().get("hits") or []):
                            url = item.get("largeImageURL") or item.get("webformatURL") or ""
                            if url and (item.get("imageWidth") or 0) >= 600:
                                add_photo(url, "pixabay", q)
                except Exception:
                    pass

            try:
                r = await client.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrnamespace": 6,
                        "gsrsearch": q,
                        "gsrlimit": 3,
                        "prop": "imageinfo",
                        "iiprop": "url|size|mime",
                        "format": "json",
                    },
                    headers={"User-Agent": "VasyaAI/2.6 (mobile-web)"},
                )
                if r.status_code == 200:
                    pages = ((r.json().get("query") or {}).get("pages") or {}).values()
                    for page in pages:
                        infos = page.get("imageinfo") or []
                        if not infos:
                            continue
                        info = infos[0]
                        mime = str(info.get("mime") or "")
                        url = info.get("url") or ""
                        if mime.startswith("image/") and "svg" not in mime and url and (info.get("width") or 0) >= 600:
                            add_photo(url, "wikimedia", q)
            except Exception:
                pass

    return {"photos": photos[:12], "sources": sorted(sources)}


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
            if req.model:
                req_m = str(req.model).strip()
                is_or_model = req_m == "openrouter/free" or req_m.endswith(":free") or req_m.startswith("openrouter/")
                is_gemini_model = req_m.startswith("gemini-")
                if is_or_model and provider["name"] == "openrouter":
                    chosen_model = req_m
                elif is_gemini_model and provider["name"].startswith("gemini_"):
                    chosen_model = req_m
                elif "/" in req_m and provider["name"].startswith("huggingface_"):
                    chosen_model = req_m
                elif provider == providers[0] and not is_or_model and not is_gemini_model:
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


def _extract_video_url(data: Any) -> Optional[str]:
    if isinstance(data, str) and data.startswith(("http://", "https://")):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("url"), str):
            return data["url"]
        if isinstance(data.get("video_url"), str):
            return data["video_url"]
        if isinstance(data.get("video"), dict) and isinstance(data["video"].get("url"), str):
            return data["video"]["url"]
    if isinstance(data, list):
        for item in data:
            found = _extract_video_url(item)
            if found:
                return found
    return None


def _parse_gradio_error(raw_data: str) -> str:
    cleaned = (raw_data or "").strip()
    if not cleaned or cleaned.lower() == "null":
        return "Gradio Space error: порожня відповідь (null) у потоці подій"
    try:
        err_obj = json.loads(cleaned)
        if err_obj is None:
            return "Gradio Space error: порожня відповідь (null) у потоці подій"
        if isinstance(err_obj, dict):
            title = str(err_obj.get("title") or "Gradio Space error").strip()
            msg = str(err_obj.get("error") or err_obj.get("message") or "").strip()
            if not msg:
                msg = json.dumps(err_obj, ensure_ascii=False)[:300]
            return f"{title}: {msg}"
    except Exception:
        pass
    return cleaned[:300]


def _build_wan_payload(
    req: VideoRequest,
    image_data: Optional[Dict[str, Any]],
    steps_val: int,
    duration_val: float,
) -> Dict[str, Any]:
    default_neg = (
        req.negative_prompt
        or "色调艳丽, 过曝, 静态, 细节模糊不清, 字幕, 风格, 作品, 画作, 画面, 静止, 整体发灰, 最差质量, 低质量, JPEG压缩残留, 丑陋的, 残缺的, 多余的手指, 画得不好的手部, 画得不好的脸部, 畸形的, 毁容的"
    )
    return {
        "data": [
            image_data,
            None,
            req.prompt,
            steps_val,
            default_neg,
            duration_val,
            1.0,
            1.0,
            42,
            True,
            4,
            "UniPCMultistep",
            3.0,
            16,
            False,
            "Built-in Lightning · 6 steps (balanced)",
            1.0,
            1.0,
            "Hello!!", "(None)", 1.0, "(None)", 1.0,
            "Hello!!", "(None)", 1.0, "(None)", 1.0,
            "Hello!!", "(None)", 1.0, "(None)", 1.0,
            "Hello!!", "(None)", 1.0, "(None)", 1.0,
            "Hello!!", "(None)", 1.0, "(None)", 1.0,
            True,
        ]
    }


async def _try_external_video_api(
    client: httpx.AsyncClient,
    req: VideoRequest,
    duration_val: float,
) -> Optional[Dict[str, Any]]:
    api_url = os.getenv("VIDEO_API_URL", "").strip()
    if not api_url:
        return None
    headers = {"Content-Type": "application/json"}
    api_key = os.getenv("VIDEO_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    with_audio = bool(True if req.with_audio is None else req.with_audio)
    payload = {
        "prompt": req.prompt,
        "image": req.image,
        "duration_seconds": duration_val,
        "frame_multiplier": 16,
        "fps": req.fps,
        "with_audio": with_audio,
        "model": req.model or AUDIO_VIDEO_DEFAULT_MODEL,
    }
    try:
        resp = await client.post(api_url, headers=headers, json=payload, timeout=20.0)
        if resp.status_code < 400:
            data = resp.json()
            url = _extract_video_url(data)
            if url:
                return {
                    "status": "complete",
                    "model": req.model or "external_video_api",
                    "video_url": url,
                    "has_audio": with_audio,
                }
    except Exception:
        return None
    return None


async def _prepare_and_submit_video_space(
    client: httpx.AsyncClient,
    req: VideoRequest,
    chosen_model: str,
    space_url: str,
) -> tuple[str, float, int]:
    hf_token = os.getenv("HF_TOKEN", "").strip()
    headers = {"Content-Type": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    img_raw = (req.image or "").strip()
    is_wan_i2v = chosen_model == WAN_SPACE_MODEL
    if is_wan_i2v and not img_raw:
        raise HTTPException(
            status_code=400,
            detail="Для генерації відео через Wan 2.2 I2V спочатку прикріпіть зображення.",
        )

    steps_val = min(6, max(4, req.num_inference_steps or 6))
    duration_val = max(3.0, min(5.0, float(req.duration_seconds or 4.0)))

    image_file_obj = None
    if img_raw.startswith("data:image/"):
        try:
            header, b64_data = img_raw.split(",", 1)
            ext = "jpg" if ("jpeg" in header or "jpg" in header) else ("webp" if "webp" in header else "png")
            img_bytes = base64.b64decode(b64_data)
            up_headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}
            up_resp = await client.post(
                f"{space_url}/gradio_api/upload",
                headers=up_headers,
                files={"files": (f"input.{ext}", img_bytes, f"image/{ext}")},
            )
            if up_resp.status_code >= 400:
                raise HTTPException(
                    status_code=502,
                    detail=f"Помилка завантаження фото на HF (HTTP {up_resp.status_code}): {up_resp.text[:200]}",
                )
            uploaded_paths = up_resp.json()
            if isinstance(uploaded_paths, list) and uploaded_paths:
                up_path = uploaded_paths[0]
                image_file_obj = {
                    "path": up_path,
                    "url": f"{space_url}/gradio_api/file={up_path}",
                    "meta": {"_type": "gradio.FileData"},
                }
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Некоректне зображення: {exc}")
    elif img_raw.startswith(("http://", "https://")):
        image_file_obj = {
            "path": img_raw,
            "url": img_raw,
            "meta": {"_type": "gradio.FileData"},
        }

    if is_wan_i2v and not image_file_obj:
        raise HTTPException(status_code=400, detail="Не вдалося обробити вхідне зображення")

    if is_wan_i2v:
        payload = _build_wan_payload(req, image_file_obj, steps_val, duration_val)
    else:
        payload = {"data": [req.prompt, duration_val, True]}

    submit_resp = await client.post(
        f"{space_url}/gradio_api/call/generate_video",
        headers=headers,
        json=payload,
    )
    if submit_resp.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"Gradio Space відхилив запит (HTTP {submit_resp.status_code}): {submit_resp.text[:200]}",
        )

    event_id = submit_resp.json().get("event_id")
    if not event_id:
        raise HTTPException(status_code=502, detail="Gradio Space не повернув event_id")

    return event_id, duration_val, steps_val


@app.post("/api/video/start")
async def start_video(req: VideoRequest):
    duration_val = max(3.0, min(5.0, float(req.duration_seconds or 4.0)))
    with_audio = bool(True if req.with_audio is None else req.with_audio)
    chosen_model, space_url, space_has_audio = _resolve_video_space(req.model, with_audio)

    async with httpx.AsyncClient(timeout=30.0) as client:
        ext = await _try_external_video_api(client, req, duration_val)
        if ext:
            return {
                "status": "complete",
                "model": ext["model"],
                "video_url": ext["video_url"],
                "duration_seconds": duration_val,
                "has_audio": bool(ext.get("has_audio")),
            }
        try:
            event_id, duration_val, steps_val = await _prepare_and_submit_video_space(client, req, chosen_model, space_url)
            return {
                "status": "started",
                "model": chosen_model,
                "event_id": event_id,
                "duration_seconds": duration_val,
                "steps": steps_val,
                "has_audio": space_has_audio,
            }
        except HTTPException as exc:
            return {
                "status": "fallback",
                "demo": True,
                "reason": str(exc.detail),
                "prompt": req.prompt,
                "duration_seconds": duration_val,
                "has_audio": space_has_audio,
            }


@app.get("/api/video/status/{event_id}")
async def check_video_status(event_id: str, model: Optional[str] = None, with_audio: bool = True):
    chosen_model, space_url, space_has_audio = _resolve_video_space(model, with_audio)
    hf_token = os.getenv("HF_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}
    stream_url = f"{space_url}/gradio_api/call/generate_video/{event_id}"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, read=8.0)) as client:
            async with client.stream("GET", stream_url, headers=headers) as resp:
                if resp.status_code >= 400:
                    body = (await resp.aread()).decode("utf-8", errors="ignore")
                    return {"status": "error", "error": f"HTTP {resp.status_code}: {body[:200]}"}

                current_event = ""
                async for line in resp.aiter_lines():
                    if line.startswith("event:"):
                        current_event = line.removeprefix("event:").strip()
                    elif line.startswith("data:"):
                        raw_data = line.removeprefix("data:").strip()
                        if current_event == "error":
                            return {"status": "error", "error": _parse_gradio_error(raw_data)}
                        if current_event == "complete":
                            try:
                                parsed = json.loads(raw_data)
                            except Exception:
                                parsed = raw_data
                            video_url = _extract_video_url(parsed)
                            if not video_url:
                                return {"status": "error", "error": "Space завершив роботу, але не повернув URL відео"}
                            return {
                                "status": "complete",
                                "model": chosen_model,
                                "video_url": video_url,
                                "has_audio": space_has_audio,
                            }
    except httpx.ReadTimeout:
        return {"status": "processing"}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}

    return {"status": "processing"}


@app.post("/api/video")
async def generate_video(req: VideoRequest):
    duration_val = max(3.0, min(5.0, float(req.duration_seconds or 4.0)))
    fps_val = int(req.fps) if req.fps else None
    with_audio = bool(True if req.with_audio is None else req.with_audio)
    chosen_model, space_url, space_has_audio = _resolve_video_space(req.model, with_audio)

    async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, read=45.0)) as client:
        ext = await _try_external_video_api(client, req, duration_val)
        if ext:
            return JSONResponse(content=ext)

        try:
            event_id, duration_val, _ = await _prepare_and_submit_video_space(client, req, chosen_model, space_url)
        except HTTPException as exc:
            return JSONResponse(
                status_code=200,
                content={
                    "status": "fallback",
                    "demo": True,
                    "reason": str(exc.detail),
                    "prompt": req.prompt,
                    "duration_seconds": duration_val,
                    "has_audio": space_has_audio,
                },
            )

        hf_token = os.getenv("HF_TOKEN", "").strip()
        stream_headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}
        stream_url = f"{space_url}/gradio_api/call/generate_video/{event_id}"

        current_event = ""
        final_payload: Any = None

        try:
            async with client.stream("GET", stream_url, headers=stream_headers) as stream_resp:
                if stream_resp.status_code >= 400:
                    body = (await stream_resp.aread()).decode("utf-8", errors="ignore")
                    return JSONResponse(
                        status_code=200,
                        content={
                            "status": "fallback",
                            "demo": True,
                            "reason": f"Stream HTTP {stream_resp.status_code}: {body[:300]}",
                            "prompt": req.prompt,
                            "duration_seconds": duration_val,
                            "has_audio": space_has_audio,
                        },
                    )

                async for line in stream_resp.aiter_lines():
                    if line.startswith("event:"):
                        current_event = line.removeprefix("event:").strip()
                    elif line.startswith("data:"):
                        raw_data = line.removeprefix("data:").strip()
                        if current_event == "error":
                            return JSONResponse(
                                status_code=200,
                                content={
                                    "status": "fallback",
                                    "demo": True,
                                    "reason": _parse_gradio_error(raw_data),
                                    "prompt": req.prompt,
                                    "duration_seconds": duration_val,
                                    "has_audio": space_has_audio,
                                },
                            )
                        if current_event == "complete":
                            try:
                                final_payload = json.loads(raw_data)
                            except Exception:
                                final_payload = raw_data
                            break
        except httpx.HTTPError as exc:
            return JSONResponse(
                status_code=200,
                content={
                    "status": "fallback",
                    "demo": True,
                    "reason": f"Таймаут очікування відео: {exc}",
                    "event_id": event_id,
                    "prompt": req.prompt,
                    "duration_seconds": duration_val,
                    "has_audio": space_has_audio,
                },
            )

        video_url = _extract_video_url(final_payload)
        if not video_url:
            return JSONResponse(content={"model": chosen_model, "result": final_payload, "has_audio": space_has_audio})

        vid_resp = await client.get(video_url, headers=stream_headers)
        if vid_resp.status_code >= 400:
            return JSONResponse(content={"model": chosen_model, "video_url": video_url, "has_audio": space_has_audio})

        media_type = vid_resp.headers.get("content-type", "video/mp4")
        resp_headers = {
            "X-Video-Model": chosen_model,
            "X-Video-Duration-Seconds": str(duration_val),
            "X-Video-Frame-Multiplier": "16",
            "X-Video-Has-Audio": str(space_has_audio).lower(),
        }
        if fps_val:
            resp_headers["X-Video-Fps"] = str(fps_val)

        return StreamingResponse(
            iter([vid_resp.content]),
            media_type=media_type if media_type.startswith("video/") else "video/mp4",
            headers=resp_headers,
        )


@app.post("/api/video/test")
async def test_video(request: Request):
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    prompt = body.get("prompt") or "cinematic drone shot over pine forest at sunset, ambient wind sound"
    req = VideoRequest(
        prompt=prompt,
        model=body.get("model"),
        image=body.get("image"),
        duration_seconds=body.get("duration_seconds", 4.0),
        fps=body.get("fps"),
        with_audio=body.get("with_audio", True),
    )
    return await generate_video(req)
