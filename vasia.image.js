(function () {
  "use strict";

  const PRESET_COLORS = {
    red: "#dc2626",
    crimson: "#b91c1c",
    blue: "#2563eb",
    cyan: "#06b6d4",
    green: "#16a34a",
    emerald: "#059669",
    yellow: "#eab308",
    gold: "#f59e0b",
    orange: "#ea580c",
    purple: "#9333ea",
    violet: "#7c3aed",
    pink: "#ec4899",
    white: "#f8fafc",
    black: "#0f172a",
    червоний: "#dc2626",
    синій: "#2563eb",
    зелений: "#16a34a",
    жовтий: "#eab308",
    помаранчевий: "#ea580c",
    фіолетовий: "#9333ea",
    рожевий: "#ec4899",
    білий: "#f8fafc",
    чорний: "#0f172a",
  };

  function hexToRgb(hex) {
    const clean = String(hex || "").replace("#", "").trim();
    if (clean.length === 3) {
      return {
        r: parseInt(clean[0] + clean[0], 16),
        g: parseInt(clean[1] + clean[1], 16),
        b: parseInt(clean[2] + clean[2], 16),
      };
    }
    if (clean.length !== 6) return { r: 220, g: 38, b: 38 };
    return {
      r: parseInt(clean.slice(0, 2), 16),
      g: parseInt(clean.slice(2, 4), 16),
      b: parseInt(clean.slice(4, 6), 16),
    };
  }

  function rgbToHsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    let h = 0, s = 0;
    const l = (max + min) / 2;
    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      switch (max) {
        case r: h = (g - b) / d + (g < b ? 6 : 0); break;
        case g: h = (b - r) / d + 2; break;
        case b: h = (r - g) / d + 4; break;
      }
      h /= 6;
    }
    return { h: h * 360, s, l };
  }

  function hslToRgb(h, s, l) {
    h = (((h % 360) + 360) % 360) / 360;
    let r, g, b;
    if (s === 0) {
      r = g = b = l;
    } else {
      const hue2rgb = (p, q, t) => {
        if (t < 0) t += 1;
        if (t > 1) t -= 1;
        if (t < 1 / 6) return p + (q - p) * 6 * t;
        if (t < 1 / 2) return q;
        if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
        return p;
      };
      const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
      const p = 2 * l - q;
      r = hue2rgb(p, q, h + 1 / 3);
      g = hue2rgb(p, q, h);
      b = hue2rgb(p, q, h - 1 / 3);
    }
    return { r: Math.round(r * 255), g: Math.round(g * 255), b: Math.round(b * 255) };
  }

  function resolveColor(input) {
    if (!input) return "#dc2626";
    const s = String(input).trim().toLowerCase();
    if (s.startsWith("#") && (s.length === 7 || s.length === 4)) return s;
    for (const [k, hex] of Object.entries(PRESET_COLORS)) {
      if (s.includes(k)) return hex;
    }
    return "#dc2626";
  }

  function drawCover(ctx, img, width, height) {
    const iw = img.naturalWidth || img.width || width;
    const ih = img.naturalHeight || img.height || height;
    const scale = Math.max(width / iw, height / ih);
    const sw = iw * scale;
    const sh = ih * scale;
    const dx = (width - sw) / 2;
    const dy = (height - sh) / 2;
    ctx.drawImage(img, dx, dy, sw, sh);
  }

  function detectIntent(prompt, hasImage) {
    const text = String(prompt || "").toLowerCase();
    const isPixel = /піксел|pixel|8-?bit|16-?bit|спрайт|sprite/.test(text);
    const isAnime = /аніме|anime|манга|manga|ічіго|ichigo|банкай|bankai|bleach/.test(text);
    const isRecolor = /колір|перефарб|волос|hair|color|recolor|червон|син|зелен|фіолет|золо/.test(text);

    if (hasImage && (isRecolor || isPixel || isAnime)) {
      return {
        kind: isRecolor ? "recolor" : (isPixel ? "pixel" : "anime"),
        color: resolveColor(text),
        pixelate: isPixel,
        pixelSize: isPixel ? 8 : 0,
        animeEdges: isAnime,
        queries: [],
      };
    }

    if (isPixel || isAnime) {
      return {
        kind: isPixel ? "pixel" : "anime",
        color: resolveColor(text),
        pixelate: isPixel,
        pixelSize: isPixel ? 8 : 0,
        animeEdges: isAnime,
        queries: [],
      };
    }

    const cleaned = text
      .replace(/[^\p{L}\p{N}\s-]+/gu, " ")
      .split(/\s+/)
      .filter((w) => w.length > 2)
      .slice(0, 4)
      .join(" ");

    return {
      kind: "scene",
      color: resolveColor(text),
      pixelate: false,
      pixelSize: 0,
      animeEdges: false,
      queries: cleaned ? [cleaned] : ["landscape nature"],
    };
  }

  async function parsePlanWithLLM(prompt, hasImage, chatEndpoint = "/api/chat") {
    const fallback = detectIntent(prompt, hasImage);
    const sys = [
      "You are a JSON director for Vasya Image Engine. Output ONLY valid JSON, no markdown.",
      'Schema: {"kind":"scene|recolor|anime|pixel","queries":["short english query"],"target":"hair|all","color":"#hex","pixelSize":0,"animeEdges":false}',
      "Rules: for anime characters, character recoloring, or pixel art, set kind to recolor/anime/pixel and queries to []. For real scenes/backgrounds, set kind to scene and 1-3 short English queries."
    ].join(" ");

    try {
      const res = await fetch(chatEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          temperature: 0.1,
          max_tokens: 220,
          messages: [
            { role: "system", content: sys },
            { role: "user", content: JSON.stringify({ prompt, hasImage }) },
          ],
        }),
      });
      if (!res.ok) return fallback;
      const data = await res.json();
      const raw = String(data.reply || "").trim();
      const match = raw.match(/\{[\s\S]*\}/);
      if (!match) return fallback;
      const parsed = JSON.parse(match[0]);
      return {
        kind: ["scene", "recolor", "anime", "pixel"].includes(parsed.kind) ? parsed.kind : fallback.kind,
        queries: Array.isArray(parsed.queries) ? parsed.queries.slice(0, 3) : fallback.queries,
        target: parsed.target === "all" ? "all" : "hair",
        color: resolveColor(parsed.color || fallback.color),
        pixelate: Boolean(parsed.pixelSize && parsed.pixelSize > 1) || fallback.pixelate,
        pixelSize: Number(parsed.pixelSize) || (fallback.pixelate ? 8 : 0),
        animeEdges: Boolean(parsed.animeEdges) || fallback.animeEdges,
      };
    } catch (_) {
      return fallback;
    }
  }

  function loadImage(src) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = src;
    });
  }

  function applyPixelate(ctx, width, height, blockSize = 8) {
    const size = Math.max(2, Math.min(32, blockSize));
    const sw = Math.max(1, Math.floor(width / size));
    const sh = Math.max(1, Math.floor(height / size));
    const temp = document.createElement("canvas");
    temp.width = sw;
    temp.height = sh;
    const tctx = temp.getContext("2d");
    tctx.imageSmoothingEnabled = false;
    tctx.drawImage(ctx.canvas, 0, 0, sw, sh);
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(temp, 0, 0, sw, sh, 0, 0, width, height);
  }

  function applyRecolor(ctx, width, height, targetHex, targetScope = "hair") {
    const imgData = ctx.getImageData(0, 0, width, height);
    const d = imgData.data;
    const targetRgb = hexToRgb(targetHex);
    const targetHsl = rgbToHsl(targetRgb.r, targetRgb.g, targetRgb.b);

    for (let i = 0; i < d.length; i += 4) {
      const r = d[i], g = d[i + 1], b = d[i + 2], a = d[i + 3];
      if (a < 16) continue;
      const py = Math.floor((i / 4) / width);

      const hsl = rgbToHsl(r, g, b);
      const isHairRegion = targetScope === "all" || (py < height * 0.62 && hsl.l < 0.72);
      const isColoredEnough = hsl.s > 0.14 || hsl.l < 0.35;

      if (isHairRegion && isColoredEnough) {
        const newRgb = hslToRgb(
          targetHsl.h,
          Math.min(1, Math.max(0.35, hsl.s * 0.7 + targetHsl.s * 0.45)),
          Math.min(0.88, Math.max(0.12, hsl.l * 0.92))
        );
        d[i] = newRgb.r;
        d[i + 1] = newRgb.g;
        d[i + 2] = newRgb.b;
      }
    }
    ctx.putImageData(imgData, 0, 0);
  }

  function applyAnimeStyle(ctx, width, height) {
    const imgData = ctx.getImageData(0, 0, width, height);
    const d = imgData.data;
    const levels = 7;
    const factor = 255 / (levels - 1);
    for (let i = 0; i < d.length; i += 4) {
      d[i] = Math.round(Math.round(d[i] / factor) * factor);
      d[i + 1] = Math.round(Math.round(d[i + 1] / factor) * factor);
      d[i + 2] = Math.round(Math.round(d[i + 2] / factor) * factor);
    }
    ctx.putImageData(imgData, 0, 0);
  }

  async function searchMedia(queries, kind = "scene") {
    const res = await fetch("/api/media/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ queries, kind }),
    });
    if (!res.ok) return { photos: [], sources: [] };
    return await res.json();
  }

  async function render(options = {}) {
    const prompt = String(options.prompt || "");
    const inputImage = options.image || null;
    const width = Number(options.width || 768);
    const height = Number(options.height || 512);
    const useLLM = options.useLLM !== false;

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");

    const plan = useLLM
      ? await parsePlanWithLLM(prompt, Boolean(inputImage), options.chatEndpoint)
      : detectIntent(prompt, Boolean(inputImage));

    const meta = { plan, sources: [], usedPhoto: null, skippedMedia: false };

    if (inputImage) {
      const img = await loadImage(inputImage);
      drawCover(ctx, img, width, height);
      if (plan.kind === "recolor") {
        applyRecolor(ctx, width, height, plan.color, plan.target || "hair");
      }
      if (plan.animeEdges || plan.kind === "anime") {
        applyAnimeStyle(ctx, width, height);
      }
      if (plan.pixelate || plan.kind === "pixel") {
        applyPixelate(ctx, width, height, plan.pixelSize || 8);
      }
      meta.skippedMedia = true;
    } else if (plan.kind === "scene" && plan.queries.length > 0) {
      const media = await searchMedia(plan.queries, plan.kind);
      meta.sources = media.sources || [];
      let drewPhoto = false;
      for (const item of (media.photos || [])) {
        try {
          const img = await loadImage(item.image_url);
          drawCover(ctx, img, width, height);
          meta.usedPhoto = item;
          drewPhoto = true;
          break;
        } catch (_) {}
      }
      if (!drewPhoto) {
        const grad = ctx.createLinearGradient(0, 0, width, height);
        grad.addColorStop(0, "#0f172a");
        grad.addColorStop(1, "#1e293b");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, width, height);
      }
    } else {
      const grad = ctx.createLinearGradient(0, 0, width, height);
      grad.addColorStop(0, "#111827");
      grad.addColorStop(1, plan.color || "#dc2626");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = "#f8fafc";
      ctx.font = "bold 24px sans-serif";
      ctx.fillText("Attach a character image for recolor/sprite edit", 28, height / 2);
      if (plan.pixelate || plan.kind === "pixel") {
        applyPixelate(ctx, width, height, plan.pixelSize || 10);
      }
      meta.skippedMedia = true;
    }

    return {
      canvas,
      dataUrl: canvas.toDataURL("image/png"),
      meta,
    };
  }

  async function renderVasiaImagePngDataUrl(optionsOrPrompt, maybeImage, maybeWidth, maybeHeight) {
    const options =
      typeof optionsOrPrompt === "string"
        ? {
            prompt: optionsOrPrompt,
            image: maybeImage || null,
            width: maybeWidth || 768,
            height: maybeHeight || 512,
          }
        : (optionsOrPrompt || {});

    const result = await render(options);
    return result.dataUrl;
  }

  const engineApi = {
    render,
    renderVasiaImagePngDataUrl,
    searchMedia,
    parsePlanWithLLM,
    detectIntent,
    applyRecolor,
    applyPixelate,
    applyAnimeStyle,
  };

  window.VasyaImageEngine = engineApi;
  window.renderVasiaImagePngDataUrl = renderVasiaImagePngDataUrl;
})();

export { render, render as renderVasyaImage, renderVasiaImagePngDataUrl };
export default window.VasyaImageEngine;
