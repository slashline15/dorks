"""
DorkMaster Search Engine
Multi-engine dorking system with anti-blocking measures.
"""

import requests
import time
import random
import os
import re
import json
import logging
from datetime import datetime
from urllib.parse import quote_plus, urlparse
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    engine: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    def to_dict(self):
        return asdict(self)


class AntiBlock:
    """Rotating headers and user-agents to reduce blocking risk."""

    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
        "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    ]

    ACCEPT_LANGUAGES = [
        "en-US,en;q=0.9",
        "en-US,en;q=0.9,pt-BR;q=0.8,pt;q=0.7",
        "en-GB,en;q=0.9,en-US;q=0.8",
        "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        "en-US,en;q=0.5",
        "pt-BR,pt;q=0.9,en;q=0.8",
    ]

    @staticmethod
    def get_headers():
        return {
            "User-Agent": random.choice(AntiBlock.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": random.choice(AntiBlock.ACCEPT_LANGUAGES),
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }


class DorkEngine:
    """Multi-engine search with anti-blocking, delays, and deduplication."""

    def __init__(self, delay_min=3, delay_max=7, max_results=20, proxy=None):
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.max_results = max_results
        self.proxy = proxy
        self.session = requests.Session()
        self._request_count = 0

        if proxy:
            self.session.proxies = {"http": proxy, "https": proxy}

    def _delay(self):
        """Smart delay with escalation every N requests."""
        delay = random.uniform(self.delay_min, self.delay_max)
        if self._request_count > 0 and self._request_count % 5 == 0:
            extra = random.uniform(2, 5)
            delay += extra
            logger.info(f"Extra delay: +{extra:.1f}s (batch cooldown at request #{self._request_count})")
        time.sleep(delay)
        self._request_count += 1
        return delay

    def _refresh_session(self):
        self.session.close()
        self.session = requests.Session()
        self.session.headers.update(AntiBlock.get_headers())
        if self.proxy:
            self.session.proxies = {"http": self.proxy, "https": self.proxy}

    # ── DuckDuckGo (primary - most reliable) ─────────────────────────

    def search_duckduckgo(self, query: str, max_results: int) -> List[SearchResult]:
        results = []
        try:
            from duckduckgo_search import DDGS

            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append(SearchResult(
                        title=r.get("title", ""),
                        url=r.get("href", ""),
                        snippet=r.get("body", ""),
                        engine="DuckDuckGo",
                    ))
            logger.info(f"DuckDuckGo: {len(results)} results")
        except ImportError:
            logger.error("duckduckgo_search not installed")
        except Exception as e:
            logger.error(f"DuckDuckGo error: {e}")
        return results

    # ── Google (secondary - heavy rate limiting) ──────────────────────

    def search_google(self, query: str, max_results: int) -> List[SearchResult]:
        results = []
        try:
            from googlesearch import search

            urls = list(search(
                query,
                num_results=max_results,
                sleep_interval=random.uniform(self.delay_min, self.delay_max),
                lang="pt",
            ))
            for url in urls:
                parsed = urlparse(url)
                path_end = url.rstrip("/").split("/")[-1] if "/" in url else ""
                title = f"{parsed.netloc} - {path_end}" if path_end else parsed.netloc
                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet="",
                    engine="Google",
                ))
            logger.info(f"Google: {len(results)} results")
        except ImportError:
            logger.error("googlesearch-python not installed")
        except Exception as e:
            logger.error(f"Google error: {e}")
        return results

    # ── Bing (fallback - moderate reliability) ────────────────────────

    def search_bing(self, query: str, max_results: int) -> List[SearchResult]:
        results = []
        try:
            from bs4 import BeautifulSoup

            self._refresh_session()
            encoded = quote_plus(query)
            pages_needed = (max_results // 10) + 1

            for page in range(pages_needed):
                if len(results) >= max_results:
                    break

                offset = page * 10
                url = f"https://www.bing.com/search?q={encoded}&first={offset + 1}&count=10"

                try:
                    self._delay()
                    resp = self.session.get(url, timeout=15)

                    if resp.status_code != 200:
                        logger.warning(f"Bing status {resp.status_code}")
                        break

                    soup = BeautifulSoup(resp.text, "html.parser")

                    for item in soup.select("li.b_algo"):
                        if len(results) >= max_results:
                            break

                        h2 = item.select_one("h2")
                        if not h2:
                            continue
                        a = h2.select_one("a")
                        if not a:
                            continue

                        title = a.get_text(strip=True)
                        link = a.get("href", "")

                        snippet_el = item.select_one(".b_caption p")
                        snippet = snippet_el.get_text(strip=True) if snippet_el else ""

                        if link and link.startswith("http"):
                            results.append(SearchResult(
                                title=title,
                                url=link,
                                snippet=snippet,
                                engine="Bing",
                            ))
                except requests.RequestException as e:
                    logger.error(f"Bing request error: {e}")
                    break

            logger.info(f"Bing: {len(results)} results")
        except ImportError:
            logger.error("beautifulsoup4 not installed")
        except Exception as e:
            logger.error(f"Bing error: {e}")
        return results

    # ── Unified search ────────────────────────────────────────────────

    def search(self, query: str, engines: List[str] = None, max_results: int = None) -> List[SearchResult]:
        max_results = max_results or self.max_results
        engines = engines or ["duckduckgo"]

        engine_map = {
            "duckduckgo": self.search_duckduckgo,
            "google": self.search_google,
            "bing": self.search_bing,
        }

        all_results = []
        seen_urls = set()

        for name in engines:
            if name not in engine_map:
                logger.warning(f"Unknown engine: {name}")
                continue

            try:
                results = engine_map[name](query, max_results)
                for r in results:
                    norm = r.url.rstrip("/").lower()
                    if norm not in seen_urls:
                        seen_urls.add(norm)
                        all_results.append(r)

                logger.info(f"After {name}: {len(all_results)} unique results total")

                if name != engines[-1]:
                    self._delay()
            except Exception as e:
                logger.error(f"Engine {name} failed: {e}")

        return all_results[:max_results]

    # ── Markdown export ───────────────────────────────────────────────

    @staticmethod
    def save_markdown(query: str, results: List[SearchResult], output_dir: str = "results") -> str:
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        safe_name = re.sub(r"[^\w\s-]", "", query)[:50].strip()
        safe_name = re.sub(r"\s+", "_", safe_name)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_name}_{ts}.md"
        filepath = os.path.join(output_dir, filename)

        engines_used = list(set(r.engine for r in results))

        lines = [
            f"# Resultados: {query}\n",
            f"> **Query:** `{query}`  ",
            f"> **Data:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}  ",
            f"> **Resultados:** {len(results)}  ",
            f"> **Motores:** {', '.join(engines_used)}\n",
            "---\n",
        ]

        for i, r in enumerate(results, 1):
            lines.append(f"### {i}. {r.title}\n")
            lines.append(f"- **URL:** [{r.url}]({r.url})")
            if r.snippet:
                lines.append(f"- **Descricao:** {r.snippet}")
            lines.append(f"- **Motor:** {r.engine}")
            lines.append(f"- **Encontrado em:** {r.timestamp}\n")

        content = "\n".join(lines)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Saved: {filepath}")
        return filepath
