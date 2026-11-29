import os
import re
from urllib.parse import quote
import requests


def needs_web_search(query: str) -> bool:
    if not query:
        return False
    q = query.lower().strip()

    triggers = [
        "новини", "сьогодні", "вчора", "завтра", "зараз", "актуальн",
        "ціна", "ціни", "скільки коштує", "курс", "погода", "матч",
        "рахунок", "результат", "хто виграв", "коли вийде", "коли вийшов",
        "що нового", "знайди", "пошукай", "пошук", "загугли", "перевір",
        "останні", "останній", "остання", "2025", "2026",
        "хто такий", "хто така", "хто такі", "що таке", "що це таке",
        "де знаходиться", "де розташований", "де живе", "біографія",
        "історія", "дата народження", "коли народився", "коли засновано",
        "офіційний", "офіційна", "версія", "оновлення", "реліз",
        "рейтинг", "топ", "факти про", "інформація про", "розклад",
        "афіша", "курс валют", "криптовалют", "біткоїн", "долар", "євро",
    ]
    if any(word in q for word in triggers):
        return True

    if re.search(
        r"\b(хто|що|де|коли|скільки|який|яка|які)\s+(такий|така|такі|це|зараз|сьогодні|у 2026|в 2026)\b",
        q,
    ):
        return True

    return False


def _search_duckduckgo(query: str, max_results: int = 4) -> list[str]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 13; Mobile) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Mobile Safari/537.36"
        )
    }
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query.strip()},
            headers=headers,
            timeout=5,
        )
        resp.raise_for_status()
        html = resp.text

        titles = re.findall(
            r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            html,
            flags=re.DOTALL,
        )
        snippets = re.findall(
            r'class="result__snippet"[^>]*>(.*?)</(?:a|div)>',
            html,
            flags=re.DOTALL,
        )

        lines: list[str] = []
        for idx in range(min(max_results, len(titles))):
            href, raw_title = titles[idx]
            title = re.sub(r"<[^>]+>", "", raw_title).strip()
            title = re.sub(r"\s+", " ", title)

            snippet = ""
            if idx < len(snippets):
                snippet = re.sub(r"<[^>]+>", "", snippets[idx]).strip()
                snippet = re.sub(r"\s+", " ", snippet)
                if len(snippet) > 280:
                    snippet = snippet[:277] + "..."

            url = href.strip()
            if title or snippet:
                lines.append(f"- {title or 'Результат'}: {snippet} (Джерело: {url})")
        return lines
    except Exception:
        return []


def _search_wikipedia_uk(query: str) -> list[str]:
    clean_q = re.sub(
        r"^(хто такий|хто така|хто такі|що таке|що це таке|знайди|пошукай|перевір)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    ).strip()
    if not clean_q:
        return []

    headers = {"User-Agent": "VasyaAI/2.1 (contact: local@example.com)"}
    try:
        search_url = (
            "https://uk.wikipedia.org/w/api.php?action=opensearch&search="
            f"{quote(clean_q)}&limit=2&namespace=0&format=json"
        )
        r = requests.get(search_url, headers=headers, timeout=4)
        r.raise_for_status()
        payload = r.json()
        titles = payload[1] if len(payload) > 1 and isinstance(payload[1], list) else []
        descriptions = payload[2] if len(payload) > 2 and isinstance(payload[2], list) else []
        links = payload[3] if len(payload) > 3 and isinstance(payload[3], list) else []

        lines: list[str] = []
        for i, t in enumerate(titles[:2]):
            desc = descriptions[i].strip() if i < len(descriptions) and descriptions[i] else ""
            link = links[i].strip() if i < len(links) and links[i] else ""
            if desc:
                if len(desc) > 280:
                    desc = desc[:277] + "..."
                lines.append(f"- Вікіпедія — {t}: {desc} (Джерело: {link})")
        return lines
    except Exception:
        return []


def tavily_search(query: str, max_results: int = 5) -> str:
    """Запасний пошук через Tavily API — активується, коли додаси TAVILY_API_KEY."""
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key or not query or not query.strip():
        return ""

    try:
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": query.strip(),
                "max_results": max_results,
                "include_answer": True,
                "search_depth": "advanced",
            },
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        formatted: list[str] = []
        answer = (data.get("answer") or "").strip()
        if answer:
            if len(answer) > 400:
                answer = answer[:397] + "..."
            formatted.append(f"Короткий підсумок пошуку: {answer}")

        for item in (data.get("results") or [])[:max_results]:
            title = (item.get("title") or "Без назви").strip()
            content = (item.get("content") or "").strip().replace("\n", " ")
            url = (item.get("url") or "").strip()
            if len(content) > 320:
                content = content[:317] + "..."
            formatted.append(f"- {title}: {content} (Джерело: {url})")

        return "\n".join(formatted)
    except Exception:
        return ""


def web_search(query: str, max_results: int = 4) -> str:
    if not query or not query.strip():
        return ""

    if os.getenv("TAVILY_API_KEY", "").strip():
        tavily_res = tavily_search(query, max_results=max_results)
        if tavily_res:
            return tavily_res

    combined: list[str] = []
    combined.extend(_search_duckduckgo(query, max_results=max_results))

    if len(combined) < 2:
        combined.extend(_search_wikipedia_uk(query))

    return "\n".join(combined[:max_results])
        
