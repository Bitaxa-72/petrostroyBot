import argparse
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.settings import config

logger = logging.getLogger(__name__)

BASE_URL = "https://spbssk.ru"
ORGANIZATION_URL = f"{BASE_URL}/organization/"
COK_URL = f"{BASE_URL}/cok/"
AJAX_URL = f"{BASE_URL}/wp-admin/admin-ajax.php"
REQUEST_TIMEOUT = 30
USER_AGENT = (
    "Mozilla/5.0 (compatible; SoyuzpetrostroyBotDataParser/1.0; "
    "+https://spbssk.ru/)"
)


def site_data_path() -> Path:
    return Path(config.SITE_DATA_FILE)


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def text_or_empty(node) -> str:
    return normalize_text(node.get_text(" ", strip=True)) if node else ""


def absolute_url(base_url: str, href: str) -> str:
    return urldefrag(urljoin(base_url, href))[0]


def is_same_site(url: str) -> bool:
    return urlparse(url).netloc == urlparse(BASE_URL).netloc


async def fetch_html(client: httpx.AsyncClient, url: str) -> str:
    response = await client.get(url)
    response.raise_for_status()
    return response.text


def parse_organization_links(html: str, page_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: set[str] = set()

    for tag in soup.select("a.catalogCompanys__grid-item[href]"):
        href = absolute_url(page_url, tag["href"])
        if is_same_site(href) and href.rstrip("/") != ORGANIZATION_URL.rstrip("/"):
            links.add(href)

    return sorted(links)


async def fetch_organization_links(client: httpx.AsyncClient) -> list[str]:
    links: list[str] = []
    seen: set[str] = set()
    after_id = 0

    for _ in range(100):
        response = await client.post(
            AJAX_URL,
            data={
                "action": "ps_catalog_org_search",
                "limit": "24",
                "after_id": str(after_id),
                "q_title": "",
                "q_build": "",
                "q_activity": "",
                "trust_only": "0",
            },
            headers={"Referer": ORGANIZATION_URL},
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") if payload.get("success") else None
        if not isinstance(data, dict):
            break

        html = data.get("html") or ""
        batch_links = parse_organization_links(html, ORGANIZATION_URL)
        for link in batch_links:
            if link not in seen:
                seen.add(link)
                links.append(link)

        new_after_id = int(data.get("after_id") or after_id or 0)
        has_more = bool(data.get("has_more"))
        if not has_more or new_after_id == after_id:
            break
        after_id = new_after_id

    if links:
        return links

    html = await fetch_html(client, ORGANIZATION_URL)
    return parse_organization_links(html, ORGANIZATION_URL)


def parse_key_value_items(container) -> dict[str, str]:
    values: dict[str, str] = {}
    if not container:
        return values

    for item in container.select("li"):
        text = text_or_empty(item)
        if ":" not in text:
            continue
        key, value = text.split(":", 1)
        key = normalize_text(key).lower()
        values[key] = normalize_text(value)

    return values


def parse_organization_page(html: str, page_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("main") or soup
    info = main.select_one(".orgInfo")
    key_values = parse_key_value_items(info)

    title = text_or_empty(main.select_one(".orgHero__title")) or text_or_empty(main.select_one("h2"))
    director = (
        key_values.get("фио директора")
        or text_or_empty(main.select_one(".orgHero__name"))
    )
    director_position = text_or_empty(main.select_one(".orgHero__job"))
    membership = text_or_empty(main.select_one(".orgHero__text"))

    description_parts = []
    for selector in [".orgInfo__title", ".orgObjects__row", ".orgInfo"]:
        for node in main.select(selector):
            text = text_or_empty(node)
            if text and text not in description_parts:
                description_parts.append(text)

    return {
        "name": title,
        "link": page_url,
        "membership": membership,
        "general_director": director,
        "director_position": director_position,
        "legal_info": {
            "full_name": key_values.get("наименование", ""),
            "short_name": key_values.get("краткое наименование", ""),
            "inn": key_values.get("инн", ""),
            "legal_address": key_values.get("юридический адрес", ""),
            "phone": key_values.get("телефон", ""),
            "email": key_values.get("e-mail", "") or key_values.get("email", ""),
            "website": key_values.get("сайт", ""),
        },
        "raw_fields": key_values,
        "description": "\n".join(description_parts[:6]),
    }


def parse_cok_page(html: str, page_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("main") or soup

    headings = [text_or_empty(h) for h in main.select("h1, h2, h3") if text_or_empty(h)]
    sections = []
    for section in main.select("section"):
        text = text_or_empty(section)
        if text and len(text) > 30:
            sections.append(text)

    links = []
    for tag in main.select("a[href]"):
        href = absolute_url(page_url, tag["href"])
        label = text_or_empty(tag)
        if label or href:
            links.append({"text": label, "url": href})

    return {
        "title": headings[0] if headings else "Центр оценки квалификаций",
        "link": page_url,
        "headings": headings,
        "sections": sections[:12],
        "links": links[:80],
        "text": text_or_empty(main)[:12000],
    }


def build_gpt_context(data: dict[str, Any]) -> str:
    organizations = data.get("organizations", [])
    cok = data.get("cok", {})

    lines = [
        "Данные сайта spbssk.ru, собранные парсером.",
        f"Дата обновления: {data.get('generated_at', '')}",
        "",
        "Каталог организаций:",
    ]

    for org in organizations:
        legal = org.get("legal_info", {})
        parts = [
            org.get("name", ""),
            f"ссылка: {org.get('link', '')}",
            f"руководитель: {org.get('general_director', '')}",
            f"членство: {org.get('membership', '')}",
            f"ИНН: {legal.get('inn', '')}",
            f"адрес: {legal.get('legal_address', '')}",
            f"контакты: {legal.get('phone', '')} {legal.get('email', '')}",
        ]
        lines.append(" - " + "; ".join(part for part in parts if part and not part.endswith(": ")))

    lines.extend(["", "Страница ЦОК:", f"ссылка: {cok.get('link', COK_URL)}"])
    for section in cok.get("sections", [])[:8]:
        lines.append(f" - {section}")

    return "\n".join(lines)


def has_open_page_intent(text: str) -> bool:
    normalized = text.lower()
    return any(
        phrase in normalized
        for phrase in (
            "открой",
            "открыть",
            "перейди",
            "перейти",
            "покажи",
            "показать",
            "карточку",
            "страницу",
            "open",
            "show",
        )
    )


def tokenize_for_match(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-zа-яё0-9]+", value.lower())
        if len(token) > 1
    }


def find_site_url_for_request(text: str, path: Path | None = None) -> str | None:
    if not text or not has_open_page_intent(text):
        return None

    normalized = text.lower()
    query_tokens = tokenize_for_match(normalized)

    try:
        data = json.loads((path or site_data_path()).read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Failed to read site data while resolving page URL")
        data = {}

    best_url = None
    best_score = 0.0

    for org in data.get("organizations", []):
        labels = [
            org.get("name", ""),
            org.get("link", "").rstrip("/").rsplit("/", 1)[-1].replace("-", " "),
            org.get("legal_info", {}).get("full_name", ""),
            org.get("legal_info", {}).get("short_name", ""),
        ]
        candidate_tokens = set()
        for label in labels:
            candidate_tokens.update(tokenize_for_match(label))
        if not candidate_tokens:
            continue

        matched = candidate_tokens & query_tokens
        if not matched:
            continue

        score = len(matched) / max(len(candidate_tokens), 1)
        if len(matched) >= 2:
            score += 1
        if score > best_score:
            best_score = score
            best_url = org.get("link")

    if best_url:
        return best_url

    if "цок" in normalized or "cok" in normalized:
        return COK_URL
    if "организац" in normalized or "каталог" in normalized:
        return ORGANIZATION_URL

    return None


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
        temp_path = Path(tmp.name)
    temp_path.replace(path)


async def refresh_site_data(output_path: Path | None = None) -> dict[str, Any]:
    output_path = output_path or site_data_path()
    headers = {"User-Agent": USER_AGENT}

    async with httpx.AsyncClient(
        timeout=REQUEST_TIMEOUT,
        headers=headers,
        follow_redirects=True,
    ) as client:
        organization_links = await fetch_organization_links(client)

        organizations = []
        for link in organization_links:
            try:
                html = await fetch_html(client, link)
                org = parse_organization_page(html, link)
                if org.get("name"):
                    organizations.append(org)
            except Exception:
                logger.exception("Failed to parse organization page: %s", link)

        cok_html = await fetch_html(client, COK_URL)
        cok = parse_cok_page(cok_html, COK_URL)

    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "base_url": BASE_URL,
            "organization_url": ORGANIZATION_URL,
            "cok_url": COK_URL,
        },
        "counts": {
            "organizations": len(organizations),
            "cok_sections": len(cok.get("sections", [])),
        },
        "organizations": organizations,
        "cok": cok,
    }
    data["gpt_context"] = build_gpt_context(data)
    write_json_atomic(output_path, data)
    logger.info(
        "Site data refreshed: %s organizations, %s COK sections -> %s",
        data["counts"]["organizations"],
        data["counts"]["cok_sections"],
        output_path,
    )
    return data


def load_site_context(path: Path | None = None) -> str:
    path = path or site_data_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("Site data file not found: %s", path)
        return ""
    except Exception:
        logger.exception("Failed to read site data file: %s", path)
        return ""

    context = data.get("gpt_context")
    if isinstance(context, str) and context.strip():
        return context.strip()
    return build_gpt_context(data)


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh spbssk.ru parsed site data.")
    parser.add_argument(
        "--output",
        default=str(site_data_path()),
        help="Path to organization_data.json",
    )
    args = parser.parse_args()

    data = asyncio.run(refresh_site_data(Path(args.output)))
    print(
        "Refreshed site data: "
        f"{data['counts']['organizations']} organizations, "
        f"{data['counts']['cok_sections']} COK sections"
    )
    print(f"Output: {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
