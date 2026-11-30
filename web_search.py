import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

TAVILY_API_KEY = (os.environ.get("TAVILY_API_KEY") or "").strip()

SEARCH_TRIGGERS = [
    "сьогодні", "зараз", "актуальн", "останн", "новин", "погод", "курс",
    "долар", "євро", "гривн", "біткоїн", "btc", "ціна", "скільки коштує",
    "хто виграв", "рахунок", "матч", "розклад", "коли вийде", "версія",
    "2025", "2026", "президент", "закон", "обстріл", "тривог", "графік",
    "світло", "відключен", "пошукай", "знайди в інтернеті", "загугли"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
}


def needs_web_search(query: str, mode: str = "auto") -> bool:
    clean_mode = (mode or "auto").strip().lower()
    if clean_mode in ("off", "false", "0", "вимк", "вимкнено"):
        return False
    if clean_mode in ("on", "true", "1", "увімк", "увімкнено"):
        return True
    q = (query or "").lower().strip()
    return any(trigger in q for trigger in SEARCH_TRIGGERS)


def _tavily_search(query: str, max_results: int = 5) -> list[dict]:
    if not TAVILY_API_KEY:
        return []
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": query,
        "search_depth": "basic",
        "include_answer": True,
        "max_results": max_results,
    }
    req = urllib.request.Request(
        "https://api.tavily.com/search",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return []

    results = []
    if data.get("answer"):
        results.append({
            "title": "Коротка відповідь з пошуку",
            "url": "tavily-summary",
            "snippet": str(data["answer"]).strip(),
        })
    for item in data.get("results") or []:
        results.append({
            "title": str(item.get("title") or "").strip(),
            "url": str(item.get("url") or "").strip(),
            "snippet": str(item.get("content") or "").strip(),
        })
    return results


def _ddg_search(query: str, max_results: int = 4) -> list[dict]:
    try:
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote_plus(query)}"
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=7) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return []

    results = []
    links = re.findall(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        html,
        flags=re.S,
    )
    snippets = re.findall(
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>|<div[^>]+class="result__snippet"[^>]*>(.*?)</div>',
        html,
        flags=re.S,
    )
    for idx, (href, raw_title) in enumerate(links[:max_results]):
        title = re.sub(r"<[^>]+>", "", raw_title).strip()
        raw_snip = ""
        if idx < len(snippets):
            raw_snip = snippets[idx][0] or snippets[idx][1] or ""
        snip = re.sub(r"<[^>]+>", "", raw_snip).strip()
        if title:
            results.append({"title": title, "url": href, "snippet": snip})
    return results


def _wiki_search(query: str) -> list[dict]:
    try:
        url = (
            "https://uk.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={urllib.parse.quote_plus(query)}&format=json&srlimit=2"
        )
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return []

    items = (data.get("query") or {}).get("search") or []
    results = []
    for it in items:
        title = str(it.get("title") or "").strip()
        snip = re.sub(r"<[^>]+>", "", str(it.get("snippet") or "")).strip()
        if title:
            results.append({
                "title": title,
                "url": f"https://uk.wikipedia.org/wiki/{urllib.parse.quote_plus(title)}",
                "snippet": snip,
            })
    return results


def web_search(query: str, max_results: int = 5) -> str:
    results = _tavily_search(query, max_results=max_results)
    if not results:
        results = _ddg_search(query, max_results=max_results)
    if not results:
        results = _wiki_search(query)
    if not results:
        return ""

    blocks = []
    for idx, r in enumerate(results, 1):
        blocks.append(f"[{idx}] {r['title']}\nДжерело: {r['url']}\nФакти: {r['snippet']}")
    return "\n\n".join(blocks)
    
