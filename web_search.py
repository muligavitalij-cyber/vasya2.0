import os
import re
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

    if re.search(r"\b(хто|що|де|коли|скільки|який|яка|які)\s+(такий|така|такі|це|зараз|сьогодні|у 2026|в 2026)\b", q):
        return True

    return False


def web_search(query: str, max_results: int = 5) -> str:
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

        results = data.get("results", [])
        for item in results[:max_results]:
            title = (item.get("title") or "Без назви").strip()
            content = (item.get("content") or "").strip().replace("\n", " ")
            url = (item.get("url") or "").strip()
            if len(content) > 320:
                content = content[:317] + "..."
            formatted.append(f"- {title}: {content} (Джерело: {url})")

        return "\n".join(formatted)
    except Exception:
        return ""
        
