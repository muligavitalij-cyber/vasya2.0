/* =============================================================================
   vasia-image.js — Vasia image 1.0
   -----------------------------------------------------------------------------
   Клієнтський генератор векторних сцен: текст -> SVG -> Canvas -> PNG data URL.
   Без зовнішніх API, ключів і серверних запитів.

   ПУБЛІЧНИЙ API (сумісний з попередньою версією):
     VASIA_IMAGE_MODEL                              { id: "vasia-image-1.0", ... }
     buildVasiaImageSvg(prompt, width, height)      -> string (SVG)
     renderVasiaImagePngDataUrl(prompt, w, h)       -> Promise<{ model, mimeType, dataUrl, svg }>

   КАРТА ФАЙЛУ (шукайте за "SECTION"):
     1  Публічні константи
     2  Математика, хеш, ГПВЧ, кольори, XML
     3  Словник ключових слів (UA/EN)
     4  Аналіз промпта -> опис сцени
     5  Палітри та "грейд" світла
     6  Контекст SVG (defs, градієнти, унікальні id)
     7  Компонування кадру (layout)
     8  Небо, світила, зорі, хмари, веселка
     9  Гори, пагорби, лінії дерев
     10 Дерева, кущі, будиночок
     11 Вода: море, ставок, річка
     12 Об'єкти: паркан, поросятко, човен, ліхтар, птахи
     13 Передній план: трава, квіти, очерет, світлячки
     14 Погода та атмосфера: туман, дощ, сніг, промені, віньєтка
     15 Складання сцени
     16 Публічні функції (SVG і PNG)
   ============================================================================= */

/* ==========================================================================
   SECTION 1 — ПУБЛІЧНІ КОНСТАНТИ
   ========================================================================== */
export const VASIA_IMAGE_MODEL = Object.freeze({
  id: "vasia-image-1.0",
  name: "Vasia image 1.0",
  provider: "Vasia",
  task: "text_to_image",
  multimodal: false,
  local: true,
});

const DEFAULT_WIDTH = 1024;
const DEFAULT_HEIGHT = 768;
const MIN_SIDE = 256;
const MAX_SIDE = 2048;
const MAX_PIXELS = 4194304; // ~4 Мп: захист пам'яті мобільних браузерів
const TAU = Math.PI * 2;

/* ==========================================================================
   SECTION 2 — МАТЕМАТИКА, ХЕШ, ГПВЧ, КОЛЬОРИ, XML
   ========================================================================== */
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (t) => t * t * (3 - 2 * t);

function f(v) {
  if (!Number.isFinite(v)) return "0";
  return String(Math.round(v * 100) / 100);
}

function xmlSafe(s) {
  let out = "";
  for (const ch of String(s == null ? "" : s)) {
    const c = ch.codePointAt(0);
    if (c === 9 || c === 10 || c === 13 || (c >= 32 && c <= 0xd7ff) || (c >= 0xe000 && c <= 0xfffd) || (c >= 0x10000 && c <= 0x10ffff)) out += ch;
  }
  return out;
}

function esc(s) {
  return xmlSafe(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function hashString(str) {
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i++) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  h = Math.imul(h ^ (h >>> 16), 2246822507);
  h = Math.imul(h ^ (h >>> 13), 3266489909);
  return (h ^ (h >>> 16)) >>> 0;
}

function makeRng(seed) {
  let a = seed >>> 0;
  const rng = function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  rng.range = (lo, hi) => lo + (hi - lo) * rng();
  rng.int = (lo, hi) => Math.floor(lo + (hi - lo + 1) * rng());
  rng.pick = (arr) => arr[Math.floor(rng() * arr.length)];
  rng.sign = () => (rng() < 0.5 ? -1 : 1);
  return rng;
}

const sub = (seed, label) => makeRng(hashString(label + ":" + seed));

function hex2rgb(h) {
  let s = String(h || "#000000").replace("#", "");
  if (s.length === 3) s = s.split("").map((c) => c + c).join("");
  const n = parseInt(s, 16);
  if (!Number.isFinite(n)) return [0, 0, 0];
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function rgb2hex(r, g, b) {
  const q = (v) => clamp(Math.round(v), 0, 255).toString(16).padStart(2, "0");
  return "#" + q(r) + q(g) + q(b);
}
function mix(a, b, t) {
  const A = hex2rgb(a), B = hex2rgb(b);
  return rgb2hex(lerp(A[0], B[0], t), lerp(A[1], B[1], t), lerp(A[2], B[2], t));
}
function shade(c, amt) {
  return amt >= 0 ? mix(c, "#ffffff", amt) : mix(c, "#000000", -amt);
}

function curveThrough(pts, closed) {
  const n = pts.length;
  if (n < 2) return "";
  const at = (i) => (closed ? pts[((i % n) + n) % n] : pts[Math.min(Math.max(i, 0), n - 1)]);
  let d = "M" + f(pts[0][0]) + " " + f(pts[0][1]);
  const segs = closed ? n : n - 1;
  for (let i = 0; i < segs; i++) {
    const p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2);
    d += "C" + f(p1[0] + (p2[0] - p0[0]) / 6) + " " + f(p1[1] + (p2[1] - p0[1]) / 6) + " " +
      f(p2[0] - (p3[0] - p1[0]) / 6) + " " + f(p2[1] - (p3[1] - p1[1]) / 6) + " " + f(p2[0]) + " " + f(p2[1]);
  }
  return closed ? d + "Z" : d;
}

function blobPoints(rng, cx, cy, rx, ry, n, jit) {
  const pts = [];
  for (let i = 0; i < n; i++) {
    const a = (TAU * i) / n;
    const k = 1 + rng.range(-jit, jit);
    pts.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]);
  }
  return pts;
}

function attrs(o) {
  let s = "";
  for (const k in o) {
    const v = o[k];
    if (v === undefined || v === null || v === false) continue;
    s += " " + k + '="' + (typeof v === "number" ? f(v) : esc(v)) + '"';
  }
  return s;
}
function tag(name, o, inner) {
  return inner === undefined ? "<" + name + attrs(o) + "/>" : "<" + name + attrs(o) + ">" + inner + "</" + name + ">";
}
const circle = (cx, cy, r, fill, o) => tag("circle", Object.assign({ cx, cy, r, fill }, o));
const ellipse = (cx, cy, rx, ry, fill, o) => tag("ellipse", Object.assign({ cx, cy, rx, ry, fill }, o));
const path = (d, fill, o) => tag("path", Object.assign({ d, fill }, o));
const rect = (x, y, w, h, fill, o) => tag("rect", Object.assign({ x, y, width: w, height: h, fill }, o));
const group = (inner, o) => tag("g", o || {}, inner);
const strokePath = (d, stroke, w, o) => tag("path", Object.assign({ d, fill: "none", stroke, "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round" }, o));

/* ==========================================================================
   SECTION 3 — СЛОВНИК КЛЮЧОВИХ СЛІВ (UA / EN)
   ========================================================================== */
const LEX = {
  night: ["ніч$", "ночі", "ночу", "ніччю", "нічн", "night", "midnight", "nighttime"],
  sunset: ["захід$", "заході", "заходу", "заходом", "закат", "sunset", "sundown"],
  sunrise: ["світан", "схід$", "сході", "сходу", "sunrise", "dawn", "daybreak", "ранок", "ранку", "ранк", "ранці", "ранн", "morning"],
  dusk: ["сутін", "вечір", "вечор", "dusk", "twilight", "evening", "сумерк", "gloaming"],
  day: ["день$", "дня$", "дні$", "днем", "денн", "полудн", "опівдні", "сонячн", "sunny", "daytime", "noon", "midday", "afternoon"],
  sun: ["сонц", "sun$", "sunny", "sunshine", "сяйв"],
  moon: ["місяц", "moon", "moonlit", "moonlight", "місячн", "moonshine", "crescent", "півмісяц"],
  stars: ["зірк", "зоряні", "зоряне", "зоряного", "starry", "stars$", "star$", "galaxy", "галактик", "milky", "чумацьк"],
  rainbow: ["веселк", "rainbow"],
  storm: ["гроз", "бур$", "бурі", "бурю", "буря", "storm", "thunder", "грім", "блискавк", "lightning", "stormy"],
  rain: ["дощ", "злив", "мряк", "мжичк", "rain$", "rainy", "raining", "drizzle", "downpour", "shower$", "showers$", "калюж", "puddle"],
  snow: ["сніг", "снігов", "сніжин", "сніжн", "метел", "завірюх", "snow", "snowy", "snowfall", "snowing", "blizzard"],
  fog: ["туман", "мла$", "млі", "мли", "fog", "foggy", "mist", "misty", "haze", "hazy", "серпанок", "серпанк"],
  winter: ["зима", "зимов", "зимі", "зиму", "зимою", "winter", "frost", "мороз", "морозн", "christmas", "різдв", "новорічн"],
  autumn: ["осін", "autumn", "fall$", "листопад"],
  spring: ["весн", "spring", "цвіт", "blossom", "bloom", "sakura", "сакур", "квітуч", "cherry"],
  summer: ["літо", "літа", "літом", "літн", "summer"],
  forest: ["ліс$", "лісі", "лісу", "лісом", "лісов", "ліси", "бір$", "бору", "борі", "сосн", "ялин", "дерев", "forest", "woods", "woodland", "pine", "fir$", "spruce", "tree", "trees", "grove", "гай$", "гаю", "гаї", "тайг", "jungle", "джунгл"],
  mountains: ["гір$", "гори", "горах", "горам", "горами", "гору", "гірськ", "скел", "вершин", "mountain", "mountains", "alps", "alpine", "peak", "peaks", "cliff", "highland", "карпат", "everest"],
  hills: ["пагорб", "пагорк", "узгір", "горб", "hill", "hills", "hilly", "rolling"],
  meadow: ["луг", "луки$", "лузі", "поле$", "поля$", "полі$", "полем", "meadow", "field", "fields", "prairie", "pasture", "пасовищ", "степ", "галявин", "glade", "grassland", "лука$"],
  village: ["село$", "селі", "сільськ", "хата$", "хату", "хаті", "хатк", "хатин", "будин", "дім$", "дому", "house", "cottage", "cabin", "village", "farm", "ферм", "садиб", "hut$"],
  pond: ["ставок", "ставк", "ставу", "ставі", "став$", "озер", "pond", "lake", "lagoon", "болот", "swamp"],
  river: ["річк", "ріка", "ріки", "річц", "річку", "потік", "струмок", "струмк", "river", "stream", "creek", "brook", "канал"],
  sea: ["мор$", "море$", "моря$", "морю$", "морем$", "морі$", "морськ", "океан", "пляж", "узбереж", "sea$", "seaside", "ocean", "beach", "coast", "shore", "bay$", "затоц", "harbor", "harbour", "гаван"],
  fence: ["паркан", "огорож", "тин$", "тину", "fence", "fencing", "palisade"],
  flowers: ["квіт", "ромашк", "мак$", "маки$", "маків", "тюльпан", "лаванд", "flower", "flowers", "daisy", "daisies", "tulip", "poppy", "poppies", "lavender", "wildflower", "bouquet"],
  pig: ["порос", "свин", "хряк", "хрюк", "pig", "pigs$", "piglet", "piggy", "hog$", "swine", "porky"],
  birds: ["птах", "птиц", "пташ", "ластів", "лелек", "журав", "ворон", "голуб", "bird", "birds", "swallow", "stork", "crane", "seagull", "чайк", "dove", "eagle", "орел", "орл", "gull", "flock", "зграя", "зграї"],
  boat: ["човен", "човн", "каное", "корабл", "яхт", "вітрил", "парусн", "boat", "ship", "sail$", "sailboat", "canoe", "yacht", "rowboat"],
  lantern: ["ліхтар", "лампа", "лампі", "лампу", "lantern", "lamp", "streetlight", "лампад", "торш"],
  warm: ["золот", "тепл", "warm", "cozy", "затишн", "homely", "golden"],
  mysterious: ["таємнич", "містичн", "mystic", "mystery", "mysterious", "magic", "magical", "чарівн", "казков", "fairy", "fantasy", "dreamy", "enchanted", "ethereal"],
  calm: ["спокій", "спокійн", "тихий", "тиха", "тихо", "calm", "peaceful", "serene", "quiet", "relax", "гармоні"],
};

function normalizePrompt(p) {
  return xmlSafe(p).toLowerCase().replace(/ё/g, "е").replace(/[’ʼ`]/g, "'").replace(/\s+/g, " ").trim().slice(0, 600);
}
function tokenize(t) {
  return t.split(/[^\p{L}\p{N}']+/u).filter(Boolean);
}
function hit(tokens, stems) {
  for (const tk of tokens) {
    for (const s of stems) {
      if (s.charCodeAt(s.length - 1) === 36) {
        if (tk === s.slice(0, -1)) return true;
      } else if (tk.startsWith(s)) return true;
    }
  }
  return false;
}

/* ==========================================================================
   SECTION 4 — АНАЛІЗ ПРОМПТА -> ОПИС СЦЕНИ
   ========================================================================== */
const BIOME_PRESETS = [
  { b: { forest: true, hills: true }, water: "none" },
  { b: { meadow: true, hills: true }, water: "none" },
  { b: { mountains: true, forest: true }, water: "none" },
  { b: { hills: true, meadow: true }, water: "pond" },
  { b: { meadow: true, village: true }, water: "none" },
  { b: { mountains: true, hills: true }, water: "river" },
  { b: { hills: true, forest: true }, water: "sea" },
];

function analyzePrompt(prompt) {
  const norm = normalizePrompt(prompt);
  const tokens = tokenize(norm);
  const seed = hashString(norm || "vasia-empty");
  const r = sub(seed, "defaults");
  const has = (k) => hit(tokens, LEX[k]);

  let time = null;
  if (has("night")) time = "night";
  else if (has("sunset")) time = "sunset";
  else if (has("sunrise")) time = "sunrise";
  else if (has("dusk")) time = "dusk";
  else if (has("day")) time = "day";
  const mentionsMoon = has("moon"), mentionsStars = has("stars"), mentionsSun = has("sun");
  const rollTime = r();
  if (!time) {
    if (mentionsMoon || mentionsStars) time = "night";
    else if (mentionsSun) time = "day";
    else time = rollTime < 0.36 ? "day" : rollTime < 0.58 ? "sunset" : rollTime < 0.74 ? "sunrise" : rollTime < 0.86 ? "dusk" : "night";
  }

  const rollWeather = r();
  let weather = "clear";
  if (has("storm")) weather = "storm";
  else if (has("rain")) weather = "rain";
  else if (has("snow")) weather = "snow";
  else if (has("fog")) weather = "fog";
  else if (rollWeather < 0.07) weather = "fog";

  const rollSeason = r();
  let season = has("autumn") ? "autumn" : has("spring") ? "spring" : has("summer") ? "summer" : null;
  if (weather === "snow" || has("winter")) season = "winter";
  if (!season) season = rollSeason < 0.55 ? "summer" : rollSeason < 0.77 ? "autumn" : "spring";
  if (season === "winter" && weather === "clear" && r() < 0.4) weather = "snow";
  const snowy = season === "winter" || weather === "snow";

  const b = { forest: has("forest"), mountains: has("mountains"), hills: has("hills"), meadow: has("meadow"), village: has("village") };
  let water = has("sea") ? "sea" : has("river") ? "river" : has("pond") ? "pond" : "none";
  const items = {
    fence: has("fence"), flowers: has("flowers"), pig: has("pig"), birds: has("birds"),
    boat: has("boat"), lantern: has("lantern"), rainbow: has("rainbow"), moon: mentionsMoon, stars: mentionsStars,
  };
  const rollWaterForBoat = r();
  if (items.boat && water === "none") water = rollWaterForBoat < 0.5 ? "pond" : "sea";
  const preset = r.pick(BIOME_PRESETS);
  if (!(b.forest || b.mountains || b.hills || b.meadow || b.village || water !== "none")) {
    Object.assign(b, preset.b);
    water = preset.water;
  }

  const dayish = time === "day" || time === "sunrise" || time === "sunset";
  const rollBirds = r(), rollFlowers = r(), rollFence = r();
  const denseFlowers = items.flowers;
  if (!items.birds && weather === "clear" && dayish && rollBirds < 0.3) items.birds = true;
  if (!items.flowers && (b.meadow || b.hills) && !snowy && rollFlowers < 0.55) items.flowers = true;
  if (!items.fence && (b.meadow || b.village) && rollFence < 0.25) items.fence = true;

  const mood = { warm: has("warm"), mysterious: has("mysterious"), calm: has("calm") };
  return { norm, seed, time, weather, season, snowy, biome: b, water, items, denseFlowers, mood };
}

/* ==========================================================================
   SECTION 5 — ПАЛІТРИ ТА "ГРЕЙД" СВІТЛА
   ========================================================================== */
const GRADES = {
  day: { sky: ["#3a78c4", "#68a6de", "#a6d0ec", "#e6f1ee"], haze: "#d3e5ee", light: "#fff3cf", shadow: "#2d4466", tint: "#fff4d8", tintAmt: 0.05, bright: 0, cloudLit: "#ffffff", cloudShade: "#bccfe4", shadowAlpha: 0.38 },
  sunrise: { sky: ["#4a6db0", "#93a4d6", "#f2b7a8", "#ffe1ae"], haze: "#f4d3bb", light: "#ffe3b5", shadow: "#3f4f80", tint: "#ffb98a", tintAmt: 0.2, bright: -0.02, cloudLit: "#ffe6c8", cloudShade: "#b79bc4", shadowAlpha: 0.4 },
  sunset: { sky: ["#2f3f7a", "#7a5a9c", "#e8836b", "#ffc680"], haze: "#f2b78c", light: "#ffd391", shadow: "#3a2d5c", tint: "#ff9a5a", tintAmt: 0.26, bright: -0.05, cloudLit: "#ffd0a0", cloudShade: "#8f5f98", shadowAlpha: 0.42 },
  dusk: { sky: ["#1f2a5a", "#4a4a8c", "#9a6fa8", "#e79a8e"], haze: "#a587b0", light: "#ffc9a0", shadow: "#232c56", tint: "#8a79c4", tintAmt: 0.3, bright: -0.18, cloudLit: "#e8b0b8", cloudShade: "#4f4482", shadowAlpha: 0.4 },
  night: { sky: ["#050b21", "#0d1b3f", "#1a2f5c", "#2c4a7a"], haze: "#35507f", light: "#b9d0ff", shadow: "#040a1c", tint: "#3a5ba0", tintAmt: 0.5, bright: -0.38, cloudLit: "#4b6199", cloudShade: "#16234a", shadowAlpha: 0.45 },
};

const NATURE = {
  summer: { grassHi: "#a9d56c", grass: "#6aa84f", grassLo: "#3e7d3e", leaf: ["#5aa04a", "#68ad4d", "#4a9444"], pine: "#2a6a4a", bladeHi: "#9fd060", bladeLo: "#3a7a3a" },
  autumn: { grassHi: "#c9b85c", grass: "#9b9440", grassLo: "#6d6a35", leaf: ["#e09a38", "#cf6a2d", "#d9b43c", "#b04a2b", "#9a9a38"], pine: "#2f6a48", bladeHi: "#d2bd62", bladeLo: "#7b6f35" },
  spring: { grassHi: "#b4de84", grass: "#7cbd57", grassLo: "#4c9446", leaf: ["#f2b7cb", "#f8d5e0", "#a6d67f", "#8fc96b"], pine: "#2a6c4c", bladeHi: "#b4e07e", bladeLo: "#438c42" },
  winter: { grassHi: "#fbfdff", grass: "#e1ecf8", grassLo: "#b4c8e2", leaf: ["#dfe9f5", "#c4d4e8"], pine: "#2b5f50", bladeHi: "#a59478", bladeLo: "#6e5f4a" },
};
const ROCK = { hi: "#b3bccd", base: "#7f8ba5", lo: "#4c5878" };

function buildPalette(scene) {
  const g = GRADES[scene.time];
  const P = {
    time: scene.time, haze: g.haze, light: g.light, shadow: g.shadow, bright: g.bright,
    tint: g.tint, tintAmt: g.tintAmt, shadowAlpha: g.shadowAlpha,
  };
  if (scene.mood.warm) { P.tint = mix(P.tint, "#ffb26b", 0.5); P.tintAmt += 0.05; }
  if (scene.mood.mysterious) { P.tint = mix(P.tint, "#7a63c9", 0.55); P.tintAmt += 0.1; P.haze = mix(P.haze, "#8a78c8", 0.25); }
  const over = { clear: 0, fog: 0.55, rain: 0.6, storm: 0.8, snow: 0.5 }[scene.weather];
  P.over = over;
  const oc = shade(mix(g.haze, "#aebfd0", 0.55), g.bright * 1.1 - (scene.weather === "storm" ? 0.22 : 0));
  P.sky = g.sky.map((c, i) => mix(c, oc, clamp(over * (0.65 + 0.12 * i), 0, 0.95)));
  P.haze = mix(P.haze, oc, over * 0.5);
  P.light = mix(P.light, oc, over * 0.55);
  P.shadowAlpha *= 1 - over * 0.65;
  P.cloudLit = mix(g.cloudLit, oc, over * 0.55);
  P.cloudShade = mix(g.cloudShade, shade(oc, -0.25), over * 0.7);
  P.oc = oc;
  P.nat = NATURE[scene.season];
  P.g = (c, a) => {
    const k = a === undefined ? 1 : a;
    return mix(shade(c, P.bright * k), P.tint, clamp(P.tintAmt * k, 0, 0.9));
  };
  return P;
}
/* ==========================================================================
   SECTION 6 — КОНТЕКСТ SVG (defs, градієнти, унікальні id)
   ========================================================================== */
function createSvgContext(scene, P, width, height) {
  const uid = "vi_" + scene.seed.toString(36) + "_" + Math.floor(Math.random() * 1e6).toString(36);
  const defs = [];
  const id = (name) => uid + "_" + name;
  const addLinearGrad = (name, x1, y1, x2, y2, stops) => {
    const gid = id(name);
    const inner = stops.map(([off, color, op]) => tag("stop", { offset: off, "stop-color": color, "stop-opacity": op })).join("");
    defs.push(tag("linearGradient", { id: gid, x1, y1, x2, y2 }, inner));
    return "url(#" + gid + ")";
  };
  const addRadialGrad = (name, cx, cy, r, stops) => {
    const gid = id(name);
    const inner = stops.map(([off, color, op]) => tag("stop", { offset: off, "stop-color": color, "stop-opacity": op })).join("");
    defs.push(tag("radialGradient", { id: gid, cx, cy, r }, inner));
    return "url(#" + gid + ")";
  };
  const addBlur = (name, stdDev, pad = 30) => {
    const fid = id(name);
    defs.push(tag("filter", { id: fid, x: -pad + "%", y: -pad + "%", width: (100 + pad * 2) + "%", height: (100 + pad * 2) + "%" }, tag("feGaussianBlur", { stdDeviation: stdDev })));
    return "url(#" + fid + ")";
  };
  const addClipRect = (name, x, y, w, h, rx = 0) => {
    const cid = id(name);
    defs.push(tag("clipPath", { id: cid }, rect(x, y, w, h, "#000", { rx })));
    return "url(#" + cid + ")";
  };

  const skyFill = addLinearGrad("sky", "0%", "0%", "0%", "100%", [
    ["0%", P.sky[0], 1],
    ["36%", P.sky[1], 1],
    ["72%", P.sky[2], 1],
    ["100%", P.sky[3], 1],
  ]);

  const hazeFill = addLinearGrad("haze", "0%", "0%", "0%", "100%", [
    ["0%", P.haze, 0],
    ["65%", P.haze, 0.25],
    ["100%", P.haze, 0.65],
  ]);

  const sunGlow = addBlur("sunGlow", Math.max(18, width * 0.035), 60);
  const softFog = addBlur("softFog", Math.max(14, width * 0.025), 40);
  const clipFrame = addClipRect("frame", 0, 0, width, height);

  return { uid, width, height, defs, id, addLinearGrad, addRadialGrad, addBlur, addClipRect, skyFill, hazeFill, sunGlow, softFog, clipFrame };
}

/* ==========================================================================
   SECTION 7 — КОМПОНУВАННЯ КАДРУ (layout)
   ========================================================================== */
function buildLayout(scene, width, height) {
  const r = sub(scene.seed, "layout");
  const horizonY = height * (scene.water === "sea" ? r.range(0.53, 0.6) : r.range(0.5, 0.58));
  const sunX = width * r.range(scene.time === "sunset" ? 0.62 : 0.22, scene.time === "sunset" ? 0.82 : 0.72);
  const sunY = horizonY * (scene.time === "sunset" || scene.time === "sunrise" ? r.range(0.45, 0.72) : r.range(0.22, 0.44));
  const lightDir = sunX < width * 0.5 ? 1 : -1;

  const waterTop = horizonY + height * 0.015;
  const waterBot = scene.water === "sea" ? height * 0.88 : scene.water === "river" ? height * 0.86 : height * 0.82;

  return {
    width,
    height,
    horizonY,
    sunX,
    sunY,
    lightDir,
    waterTop,
    waterBot,
    groundTop: horizonY + height * 0.08,
    fgTop: height * 0.74,
  };
}

/* ==========================================================================
   SECTION 8 — НЕБО, СВІТИЛА, ЗОРІ, ХМАРИ, ВЕСЕЛКА
   ========================================================================== */
function renderSky(scene, P, ctx, L) {
  const parts = [rect(0, 0, L.width, L.height, ctx.skyFill)];

  if (scene.time === "night" || scene.items.stars) {
    const r = sub(scene.seed, "stars");
    const count = scene.weather === "storm" ? 28 : scene.weather === "rain" ? 40 : 120;
    const starNodes = [];
    for (let i = 0; i < count; i++) {
      const sx = r.range(0, L.width);
      const sy = r.range(0, L.horizonY * 0.92);
      const sr = r.range(0.7, 2.2);
      const op = r.range(0.25, 0.95) * (1 - P.over * 0.75);
      starNodes.push(circle(sx, sy, sr, "#eef5ff", { opacity: op }));
    }
    parts.push(group(starNodes.join(""), { "data-layer": "stars" }));
  }

  const showMoon = scene.time === "night" || scene.items.moon;
  if (showMoon && scene.weather !== "storm") {
    const mx = L.width * 0.78, my = L.height * 0.17, mr = Math.min(L.width, L.height) * 0.045;
    const halo = ctx.addRadialGrad("moonHalo", mx, my, mr * 4.5, [
      ["0%", P.light, 0.35],
      ["45%", P.light, 0.1],
      ["100%", P.light, 0],
    ]);
    parts.push(circle(mx, my, mr * 4.2, halo));
    parts.push(circle(mx, my, mr, P.g("#f4f8ff", 0.3)));
    parts.push(circle(mx + mr * 0.25, my - mr * 0.18, mr * 0.22, P.g("#c8d6eb", 0.4), { opacity: 0.45 }));
  }

  if (!showMoon && scene.weather !== "storm") {
    const sr = Math.min(L.width, L.height) * (scene.time === "sunset" || scene.time === "sunrise" ? 0.068 : 0.048);
    const glow = ctx.addRadialGrad("sunGlowGrad", L.sunX, L.sunY, sr * 5.5, [
      ["0%", P.light, 0.85],
      ["35%", P.light, 0.3],
      ["100%", P.light, 0],
    ]);
    parts.push(circle(L.sunX, L.sunY, sr * 5.5, glow, { filter: ctx.sunGlow }));
    parts.push(circle(L.sunX, L.sunY, sr, P.light));
  }

  const cloudCount = scene.weather === "storm" ? 9 : scene.weather === "rain" ? 7 : 5;
  const rClouds = sub(scene.seed, "clouds");
  const cloudNodes = [];
  for (let i = 0; i < cloudCount; i++) {
    const cx = rClouds.range(-L.width * 0.1, L.width * 1.1);
    const cy = rClouds.range(L.height * 0.07, L.horizonY * 0.65);
    const w = rClouds.range(L.width * 0.14, L.width * 0.32);
    const h = w * rClouds.range(0.18, 0.3);
    const puffs = [];
    const nPuffs = rClouds.int(4, 7);
    for (let j = 0; j < nPuffs; j++) {
      const px = cx + lerp(-w * 0.4, w * 0.4, j / Math.max(1, nPuffs - 1));
      const py = cy + rClouds.range(-h * 0.35, h * 0.2);
      const pr = h * rClouds.range(0.45, 0.85);
      puffs.push(ellipse(px, py, pr * 1.25, pr * 0.72, P.cloudShade, { opacity: 0.72 }));
      puffs.push(ellipse(px + L.lightDir * 3, py - pr * 0.18, pr * 1.05, pr * 0.56, P.cloudLit, { opacity: 0.62 }));
    }
    cloudNodes.push(group(puffs.join("")));
  }
  parts.push(group(cloudNodes.join(""), { "data-layer": "clouds", filter: ctx.softFog }));

  if (scene.items.rainbow && scene.weather !== "storm") {
    const cx = L.width * 0.5, cy = L.horizonY * 1.06;
    const baseR = Math.min(L.width * 0.46, L.height * 0.55);
    const bands = ["#ff595e", "#ff924c", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93"];
    const rNodes = bands.map((col, idx) => {
      const rad = baseR - idx * 7;
      const d = `M ${f(cx - rad)} ${f(cy)} A ${f(rad)} ${f(rad)} 0 0 1 ${f(cx + rad)} ${f(cy)}`;
      return strokePath(d, P.g(col, 0.4), 7, { opacity: 0.28 * (1 - P.over * 0.6) });
    });
    parts.push(group(rNodes.join(""), { "data-layer": "rainbow", filter: ctx.softFog }));
  }

  return group(parts.join(""), { "data-layer": "sky" });
}

/* ==========================================================================
   SECTION 9 — ГОРИ, ПАГОРБИ, ЛІНІЇ ДЕРЕВ
   ========================================================================== */
function ridgePath(rng, width, baseY, amp, segments, bottomY) {
  const pts = [[0, bottomY]];
  pts.push([0, baseY + rng.range(-amp * 0.3, amp * 0.3)]);
  for (let i = 1; i < segments; i++) {
    const x = (width * i) / segments;
    const peak = i % 2 === 1 ? -rng.range(0.45, 1.0) : rng.range(0.1, 0.45);
    pts.push([x, baseY + peak * amp]);
  }
  pts.push([width, baseY + rng.range(-amp * 0.3, amp * 0.3)]);
  pts.push([width, bottomY]);
  return curveThrough(pts, true);
}

function renderTerrain(scene, P, ctx, L) {
  const parts = [];
  const rM = sub(scene.seed, "mountains");
  const rH = sub(scene.seed, "hills");

  if (scene.biome.mountains) {
    const mBack = ridgePath(rM, L.width, L.horizonY - L.height * 0.14, L.height * 0.18, 9, L.horizonY + 24);
    parts.push(path(mBack, mix(P.g(ROCK.base, 0.45), P.haze, 0.55), { opacity: 0.88 }));

    const mFront = ridgePath(rM, L.width, L.horizonY - L.height * 0.06, L.height * 0.12, 7, L.horizonY + 30);
    parts.push(path(mFront, mix(P.g(ROCK.lo, 0.6), P.haze, 0.35), { opacity: 0.94 }));

    if (scene.snowy) {
      const snowCap = ridgePath(rM, L.width, L.horizonY - L.height * 0.17, L.height * 0.08, 9, L.horizonY - L.height * 0.08);
      parts.push(path(snowCap, P.g("#f2f7fc", 0.35), { opacity: 0.72 }));
    }
  }

  if (scene.biome.hills || !scene.biome.mountains) {
    const h1 = ridgePath(rH, L.width, L.horizonY + L.height * 0.01, L.height * 0.06, 6, L.height);
    parts.push(path(h1, mix(P.g(P.nat.grassLo, 0.55), P.haze, 0.32)));
  }

  const h2 = ridgePath(rH, L.width, L.groundTop, L.height * 0.045, 5, L.height);
  parts.push(path(h2, P.g(P.nat.grass, 0.7)));

  if (scene.biome.forest) {
    const rF = sub(scene.seed, "treeline");
    const treeNodes = [];
    const step = Math.max(18, L.width / 46);
    for (let x = -step; x <= L.width + step; x += step) {
      const ty = L.horizonY + rF.range(-8, 22);
      const h = rF.range(28, 68);
      const col = rF.pick(P.nat.leaf);
      const shadeCol = mix(col, P.shadow, P.shadowAlpha);
      treeNodes.push(ellipse(x, ty - h * 0.45, step * 0.78, h * 0.55, shadeCol));
      treeNodes.push(ellipse(x + L.lightDir * 3, ty - h * 0.52, step * 0.58, h * 0.4, P.g(col, 0.85)));
    }
    parts.push(group(treeNodes.join(""), { "data-layer": "treeline" }));
  }

  return group(parts.join(""), { "data-layer": "terrain" });
}

/* ==========================================================================
   SECTION 10 — ДЕРЕВА, КУЩІ, БУДИНОЧОК
   ========================================================================== */
function drawTree(rng, P, x, y, scale, isPine) {
  const trunkH = 56 * scale, trunkW = 10 * scale;
  const trunk = rect(x - trunkW * 0.5, y - trunkH, trunkW, trunkH, P.g("#6b4a35", 0.8), { rx: trunkW * 0.35 });
  const shadow = ellipse(x + L_shadowOffset(P), y + 4 * scale, 34 * scale, 9 * scale, P.shadow, { opacity: P.shadowAlpha * 0.65 });

  if (isPine) {
    const tiers = [0, 1, 2].map((i) => {
      const tw = (52 - i * 11) * scale;
      const th = (48 - i * 6) * scale;
      const ty = y - trunkH * 0.65 - i * 24 * scale;
      const d = `M ${f(x)} ${f(ty - th)} L ${f(x + tw * 0.5)} ${f(ty)} L ${f(x - tw * 0.5)} ${f(ty)} Z`;
      return path(d, P.g(P.nat.pine, 0.85));
    });
    return group(shadow + trunk + tiers.join(""));
  }

  const crowns = [];
  for (let i = 0; i < 4; i++) {
    const pts = blobPoints(rng, x + rng.range(-18, 18) * scale, y - trunkH - rng.range(4, 24) * scale, rng.range(20, 30) * scale, rng.range(16, 24) * scale, 8, 0.14);
    const col = rng.pick(P.nat.leaf);
    crowns.push(path(curveThrough(pts, true), P.g(col, 0.9), { opacity: 0.92 }));
  }
  return group(shadow + trunk + crowns.join(""));
}

function L_shadowOffset(P) {
  return P.time === "sunset" ? -16 : P.time === "sunrise" ? 16 : 6;
}

function renderProps(scene, P, L) {
  const parts = [];
  const r = sub(scene.seed, "props");

  if (scene.biome.forest || scene.biome.meadow) {
    const count = scene.biome.forest ? 5 : 2;
    for (let i = 0; i < count; i++) {
      const tx = lerp(L.width * 0.08, L.width * 0.92, i / Math.max(1, count - 1)) + r.range(-28, 28);
      const ty = L.groundTop + r.range(16, L.height * 0.12);
      const isPine = scene.snowy || (scene.biome.forest && r() < 0.45);
      parts.push(drawTree(r, P, tx, ty, r.range(0.7, 1.25), isPine));
    }
  }

  if (scene.biome.village) {
    const hx = L.width * r.range(0.66, 0.82);
    const hy = L.groundTop + L.height * 0.08;
    const hw = 112, hh = 66;
    const wall = rect(hx - hw * 0.5, hy - hh, hw, hh, P.g("#efe7d6", 0.85), { rx: 4 });
    const roof = path(`M ${f(hx - hw * 0.62)} ${f(hy - hh + 4)} L ${f(hx)} ${f(hy - hh - 46)} L ${f(hx + hw * 0.62)} ${f(hy - hh + 4)} Z`, P.g("#9e473a", 0.85));
    const winGlow = scene.time === "night" || scene.time === "dusk" ? "#ffd27d" : "#7fa9c9";
    const win1 = rect(hx - 32, hy - 44, 20, 20, winGlow, { rx: 2 });
    const win2 = rect(hx + 12, hy - 44, 20, 20, winGlow, { rx: 2 });
    const door = rect(hx - 10, hy - 34, 20, 34, P.g("#6b442a", 0.8), { rx: 2 });
    parts.push(group(ellipse(hx, hy + 5, hw * 0.62, 11, P.shadow, { opacity: P.shadowAlpha * 0.6 }) + wall + roof + win1 + win2 + door));
  }

  return group(parts.join(""), { "data-layer": "props" });
}

/* ==========================================================================
   SECTION 11 — ВОДА: МОРЕ, СТАВОК, РІЧКА
   ========================================================================== */
function renderWater(scene, P, ctx, L) {
  if (scene.water === "none") return "";
  const waterGrad = ctx.addLinearGrad("waterGrad", "0%", "0%", "0%", "100%", [
    ["0%", mix(P.g("#3d7ea6", 0.7), P.haze, 0.35), 0.94],
    ["55%", P.g("#275d82", 0.8), 0.97],
    ["100%", P.g("#173b57", 0.9), 1],
  ]);

  const parts = [];
  if (scene.water === "sea") {
    parts.push(rect(0, L.horizonY, L.width, L.waterBot - L.horizonY, waterGrad));
  } else if (scene.water === "river") {
    const d = `M ${f(L.width * 0.35)} ${f(L.horizonY)} C ${f(L.width * 0.15)} ${f(L.horizonY + 90)}, ${f(L.width * 0.75)} ${f(L.horizonY + 150)}, ${f(L.width * 0.42)} ${f(L.height)} L ${f(L.width * 0.88)} ${f(L.height)} C ${f(L.width * 0.98)} ${f(L.horizonY + 150)}, ${f(L.width * 0.56)} ${f(L.horizonY + 90)}, ${f(L.width * 0.64)} ${f(L.horizonY)} Z`;
    parts.push(path(d, waterGrad));
  } else {
    parts.push(ellipse(L.width * 0.36, L.horizonY + L.height * 0.14, L.width * 0.28, L.height * 0.085, waterGrad));
  }

  const rW = sub(scene.seed, "ripples");
  const ripples = [];
  for (let i = 0; i < 16; i++) {
    const ry = lerp(L.horizonY + 12, L.waterBot - 10, i / 16);
    const rx = L.sunX + rW.range(-95, 95);
    const rw = rW.range(18, 86) * (0.6 + (i / 16) * 0.8);
    ripples.push(strokePath(`M ${f(rx - rw * 0.5)} ${f(ry)} L ${f(rx + rw * 0.5)} ${f(ry)}`, P.light, 2, { opacity: 0.22 + (i / 16) * 0.25 }));
  }
  parts.push(group(ripples.join(""), { "data-layer": "ripples" }));

  return group(parts.join(""), { "data-layer": "water" });
}

/* ==========================================================================
   SECTION 12 — ОБ'ЄКТИ: ПАРКАН, ПОРОСЯТКО, ЧОВЕН, ЛІХТАР, ПТАХИ
   ========================================================================== */
function renderObjects(scene, P, L) {
  const parts = [];
  const items = scene.items;

  if (items.fence) {
    const fy = L.fgTop - 16;
    const posts = [];
    for (let x = 24; x < L.width - 16; x += 64) {
      posts.push(rect(x, fy - 42, 12, 58, P.g("#7c5338", 0.8), { rx: 3 }));
    }
    const rails = rect(0, fy - 28, L.width, 8, P.g("#8c5e3f", 0.8), { rx: 2 }) + rect(0, fy - 10, L.width, 8, P.g("#754d33", 0.8), { rx: 2 });
    parts.push(group(rails + posts.join(""), { "data-layer": "fence" }));
  }

  if (items.pig) {
    const px = L.width * 0.56, py = L.fgTop + 26;
    const shadow = ellipse(px, py + 32, 54, 12, P.shadow, { opacity: P.shadowAlpha * 0.7 });
    const body = ellipse(px, py, 52, 34, P.g("#f5a6b8", 0.85));
    const head = circle(px - 44, py - 6, 23, P.g("#f5a6b8", 0.85));
    const snout = ellipse(px - 64, py - 3, 11, 9, P.g("#e6899f", 0.85));
    const ear = path(`M ${f(px - 36)} ${f(py - 20)} L ${f(px - 22)} ${f(py - 42)} L ${f(px - 14)} ${f(py - 18)} Z`, P.g("#df7f96", 0.85));
    const eye = circle(px - 48, py - 13, 3.3, "#1f2430");
    const legs = [px - 26, px - 8, px + 14, px + 28].map((lx) => rect(lx, py + 18, 11, 18, P.g("#e2849a", 0.85), { rx: 4 })).join("");
    const tail = strokePath(`M ${f(px + 50)} ${f(py - 4)} Q ${f(px + 72)} ${f(py - 18)} ${f(px + 65)} ${f(py - 29)}`, P.g("#e6899f", 0.85), 4.5);
    parts.push(group(shadow + legs + body + head + snout + ear + eye + tail, { "data-layer": "pig" }));
  }

  if (items.boat && scene.water !== "none") {
    const bx = L.width * 0.34, by = L.horizonY + L.height * 0.14;
    const hull = path(`M ${f(bx - 46)} ${f(by)} Q ${f(bx)} ${f(by + 24)} ${f(bx + 48)} ${f(by)} Z`, P.g("#6e432b", 0.85));
    const mast = rect(bx - 2, by - 64, 4, 64, P.g("#4d3222", 0.8));
    const sail = path(`M ${f(bx + 2)} ${f(by - 60)} Q ${f(bx + 36)} ${f(by - 32)} ${f(bx + 2)} ${f(by - 8)} Z`, P.g("#f7f4eb", 0.6), { opacity: 0.92 });
    parts.push(group(hull + mast + sail, { "data-layer": "boat" }));
  }

  if (items.lantern) {
    const lx = L.width * 0.83, ly = L.fgTop + 28;
    const post = rect(lx - 4, ly - 110, 8, 114, P.g("#2b3340", 0.85), { rx: 3 });
    const glow = circle(lx, ly - 114, 34, "#ffd27d", { opacity: 0.32 });
    const bulb = rect(lx - 13, ly - 128, 26, 28, "#ffe49e", { rx: 6 });
    const cap = path(`M ${f(lx - 20)} ${f(ly - 128)} L ${f(lx)} ${f(ly - 144)} L ${f(lx + 20)} ${f(ly - 128)} Z`, P.g("#2b3340", 0.85));
    parts.push(group(glow + post + bulb + cap, { "data-layer": "lantern" }));
  }

  if (items.birds) {
    const rB = sub(scene.seed, "birds");
    const flock = [];
    for (let i = 0; i < 9; i++) {
      const bx = L.width * 0.22 + i * 24 + rB.range(-10, 10);
      const by = L.horizonY * rB.range(0.32, 0.62) + Math.abs(i - 4) * 5;
      const w = rB.range(7, 12);
      const d = `M ${f(bx - w)} ${f(by + 3)} Q ${f(bx - w * 0.4)} ${f(by - 5)} ${f(bx)} ${f(by)} Q ${f(bx + w * 0.4)} ${f(by - 5)} ${f(bx + w)} ${f(by + 3)}`;
      flock.push(strokePath(d, P.shadow, 2.2, { opacity: 0.72 }));
    }
    parts.push(group(flock.join(""), { "data-layer": "birds" }));
  }

  return group(parts.join(""), { "data-layer": "objects" });
}

/* ==========================================================================
   SECTION 13 — ПЕРЕДНІЙ ПЛАН: ТРАВА, КВІТИ, ОЧЕРЕТ, СВІТЛЯЧКИ
   ========================================================================== */
function renderForeground(scene, P, L) {
  const r = sub(scene.seed, "foreground");
  const parts = [];

  if (!scene.snowy) {
    const blades = [];
    const count = Math.round(L.width / 16);
    for (let i = 0; i < count; i++) {
      const gx = r.range(0, L.width);
      const gy = r.range(L.fgTop, L.height);
      const h = r.range(16, 36);
      const lean = r.range(-12, 12);
      const col = i % 2 === 0 ? P.nat.bladeHi : P.nat.bladeLo;
      blades.push(strokePath(`M ${f(gx)} ${f(gy)} Q ${f(gx + lean * 0.5)} ${f(gy - h * 0.6)} ${f(gx + lean)} ${f(gy - h)}`, P.g(col, 0.85), 2.4, { opacity: 0.88 }));
    }
    parts.push(group(blades.join(""), { "data-layer": "grass" }));
  }

  if (scene.items.flowers && !scene.snowy) {
    const fCount = scene.denseFlowers ? 68 : 26;
    const palette = ["#fff6a3", "#ff9aa2", "#ffffff", "#c7ceea", "#ffdac1"];
    const fl = [];
    for (let i = 0; i < fCount; i++) {
      const fx = r.range(12, L.width - 12);
      const fy = r.range(L.fgTop - 10, L.height - 16);
      const fr = r.range(3.2, 6.4);
      const fc = r.pick(palette);
      fl.push(circle(fx, fy, fr, P.g(fc, 0.6), { opacity: 0.92 }));
      fl.push(circle(fx, fy, fr * 0.35, "#f5b700"));
    }
    parts.push(group(fl.join(""), { "data-layer": "flowers" }));
  }

  if (scene.water === "pond" || scene.water === "river") {
    const reeds = [];
    for (let i = 0; i < 18; i++) {
      const rx = L.width * 0.14 + i * 16 + r.range(-6, 6);
      const ry = L.horizonY + L.height * 0.22 + r.range(-12, 18);
      const h = r.range(30, 58);
      reeds.push(strokePath(`M ${f(rx)} ${f(ry)} Q ${f(rx + 6)} ${f(ry - h * 0.5)} ${f(rx + 2)} ${f(ry - h)}`, P.g("#4b7844", 0.8), 2.5));
      reeds.push(ellipse(rx + 2, ry - h + 4, 3.2, 8.5, P.g("#6b442a", 0.8)));
    }
    parts.push(group(reeds.join(""), { "data-layer": "reeds" }));
  }

  if (scene.time === "night" || scene.mood.mysterious) {
    const fireflies = [];
    for (let i = 0; i < 22; i++) {
      const fx = r.range(20, L.width - 20);
      const fy = r.range(L.horizonY + 20, L.height - 20);
      fireflies.push(circle(fx, fy, r.range(2, 4.2), "#e9ff8a", { opacity: r.range(0.4, 0.92) }));
    }
    parts.push(group(fireflies.join(""), { "data-layer": "fireflies" }));
  }

  return group(parts.join(""), { "data-layer": "foreground" });
}

/* ==========================================================================
   SECTION 14 — ПОГОДА ТА АТМОСФЕРА: ТУМАН, ДОЩ, СНІГ, ПРОМЕНІ, ВІНЬЄТКА
   ========================================================================== */
function renderAtmosphere(scene, P, ctx, L) {
  const parts = [];

  if (scene.weather === "fog" || P.over > 0.2) {
    parts.push(rect(0, L.horizonY * 0.65, L.width, L.height - L.horizonY * 0.65, ctx.hazeFill, { filter: ctx.softFog, opacity: clamp(P.over * 0.72, 0.12, 0.68) }));
  }

  if (scene.weather === "rain" || scene.weather === "storm") {
    const rR = sub(scene.seed, "rain");
    const drops = [];
    for (let i = 0; i < 160; i++) {
      const x = rR.range(0, L.width);
      const y = rR.range(0, L.height);
      const len = rR.range(14, 28);
      drops.push(strokePath(`M ${f(x)} ${f(y)} L ${f(x - 4)} ${f(y + len)}`, "#cfe4ff", 1.2, { opacity: 0.34 }));
    }
    parts.push(group(drops.join(""), { "data-layer": "rain" }));
  }

  if (scene.snowy) {
    const rS = sub(scene.seed, "snow");
    const flakes = [];
    for (let i = 0; i < 130; i++) {
      flakes.push(circle(rS.range(0, L.width), rS.range(0, L.height), rS.range(1.6, 4.4), "#f7fbff", { opacity: rS.range(0.45, 0.9) }));
    }
    parts.push(group(flakes.join(""), { "data-layer": "snow" }));
  }

  const vig = ctx.addRadialGrad("vignette", L.width * 0.5, L.height * 0.5, Math.max(L.width, L.height) * 0.72, [
    ["55%", "#000000", 0],
    ["100%", "#050914", scene.time === "night" ? 0.52 : 0.28],
  ]);
  parts.push(rect(0, 0, L.width, L.height, vig));

  return group(parts.join(""), { "data-layer": "atmosphere" });
}

/* ==========================================================================
   SECTION 15 — СКЛАДАННЯ СЦЕНИ
   ========================================================================== */
function normalizeDimensions(width, height) {
  let w = Number.isFinite(width) ? Math.round(width) : DEFAULT_WIDTH;
  let h = Number.isFinite(height) ? Math.round(height) : DEFAULT_HEIGHT;
  w = clamp(w, MIN_SIDE, MAX_SIDE);
  h = clamp(h, MIN_SIDE, MAX_SIDE);
  const pixels = w * h;
  if (pixels > MAX_PIXELS) {
    const scale = Math.sqrt(MAX_PIXELS / pixels);
    w = Math.max(MIN_SIDE, Math.round(w * scale));
    h = Math.max(MIN_SIDE, Math.round(h * scale));
  }
  return { width: w, height: h };
}

/* ==========================================================================
   SECTION 16 — ПУБЛІЧНІ ФУНКЦІЇ (SVG І PNG)
   ========================================================================== */
export function buildVasiaImageSvg(prompt = "", width = DEFAULT_WIDTH, height = DEFAULT_HEIGHT) {
  const dims = normalizeDimensions(width, height);
  const scene = analyzePrompt(prompt);
  const P = buildPalette(scene);
  const ctx = createSvgContext(scene, P, dims.width, dims.height);
  const L = buildLayout(scene, dims.width, dims.height);

  const layers = [
    renderSky(scene, P, ctx, L),
    renderTerrain(scene, P, ctx, L),
    renderWater(scene, P, ctx, L),
    renderProps(scene, P, L),
    renderObjects(scene, P, L),
    renderForeground(scene, P, L),
    renderAtmosphere(scene, P, ctx, L),
  ].join("\n  ");

  const caption = esc(String(prompt || "").trim().slice(0, 90));
  const badge = caption
    ? tag("text", { x: 20, y: dims.height - 16, fill: "#ffffff", opacity: 0.55, "font-family": "system-ui, -apple-system, sans-serif", "font-size": 13 }, "Vasia image 1.0 · " + caption)
    : "";

  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    tag(
      "svg",
      {
        xmlns: "http://www.w3.org/2000/svg",
        viewBox: `0 0 ${dims.width} ${dims.height}`,
        width: dims.width,
        height: dims.height,
        role: "img",
        "aria-label": caption || "Vasia image 1.0",
      },
      tag("defs", {}, ctx.defs.join("\n    ")) +
        "\n  " +
        group(layers, { "clip-path": ctx.clipFrame }) +
        (badge ? "\n  " + badge : "")
    ),
  ].join("\n");
}

export async function renderVasiaImagePngDataUrl(prompt = "", width = DEFAULT_WIDTH, height = DEFAULT_HEIGHT) {
  const dims = normalizeDimensions(width, height);
  const svg = buildVasiaImageSvg(prompt, dims.width, dims.height);

  if (typeof document === "undefined" || typeof Blob === "undefined" || typeof Image === "undefined") {
    return {
      model: VASIA_IMAGE_MODEL.id,
      mimeType: "image/svg+xml",
      dataUrl: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg),
      svg,
    };
  }

  const blob = new Blob([svg], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);

  try {
    const img = await new Promise((resolve, reject) => {
      const el = new Image();
      el.decoding = "async";
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("Не вдалося завантажити SVG у Image()"));
      el.src = url;
    });

    const canvas = document.createElement("canvas");
    canvas.width = dims.width;
    canvas.height = dims.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      throw new Error("2D Canvas недоступний");
    }
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, dims.width, dims.height);

    return {
      model: VASIA_IMAGE_MODEL.id,
      mimeType: "image/png",
      dataUrl: canvas.toDataURL("image/png"),
      svg,
    };
  } finally {
    URL.revokeObjectURL(url);
  }
}
