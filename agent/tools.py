"""
agent/tools.py
─────────────
All LangChain tools available to the ArtStudy agent.

Web search: DuckDuckGo (no API key required).
Wikipedia is always available for encyclopedic / factual queries.
"""
from __future__ import annotations

import logging
import os
import random
import time
from typing import TYPE_CHECKING

from langchain.tools import tool
from langchain_community.utilities import WikipediaAPIWrapper
from langchain_community.tools import WikipediaQueryRun

if TYPE_CHECKING:
    from langchain.tools import BaseTool

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Internal search helpers — Tavily primary, DuckDuckGo fallback with retry
# ─────────────────────────────────────────────────────────────────────────────

def _is_ratelimit(exc: Exception) -> bool:
    """Return True when the exception looks like a DuckDuckGo 202 rate limit."""
    msg = str(exc).lower()
    return "ratelimit" in msg or "202" in msg or "rate limit" in msg


def _invoke_with_retry(invoke_fn, query: str, max_attempts: int = 3) -> str:
    """Call invoke_fn(query) with exponential backoff on rate-limit errors."""
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return str(invoke_fn(query))
        except Exception as exc:
            last_exc = exc
            if _is_ratelimit(exc) and attempt < max_attempts - 1:
                sleep_for = (2 ** attempt) + random.uniform(0.5, 2.0)
                logger.warning(
                    "Search rate limit (attempt %d/%d) — retrying in %.1fs…",
                    attempt + 1, max_attempts, sleep_for,
                )
                time.sleep(sleep_for)
            else:
                raise
    raise last_exc  # type: ignore[misc]


def _search(query: str, max_results: int = 5) -> str:
    """Run a web search: Tavily when key is present, else DuckDuckGo with retry."""
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(max_results=max_results, tavily_api_key=tavily_key)
            return str(tool.invoke(query))
        except Exception as exc:
            logger.warning("Tavily search failed, falling back to DuckDuckGo: %s", exc)

    from langchain_community.tools import DuckDuckGoSearchRun
    return _invoke_with_retry(DuckDuckGoSearchRun().invoke, query)


def _search_links(query: str, max_results: int = 8) -> str:
    """Run a structured search returning titles, URLs, and snippets."""
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(max_results=max_results, tavily_api_key=tavily_key)
            return str(tool.invoke(query))
        except Exception as exc:
            logger.warning("Tavily (links) failed, falling back to DuckDuckGo: %s", exc)

    try:
        from langchain_community.tools import DuckDuckGoSearchResults
        return _invoke_with_retry(DuckDuckGoSearchResults(num_results=max_results).invoke, query)
    except Exception as exc:
        logger.warning("DuckDuckGoSearchResults failed, using DuckDuckGoSearchRun: %s", exc)
        from langchain_community.tools import DuckDuckGoSearchRun
        return _invoke_with_retry(DuckDuckGoSearchRun().invoke, query)


def _build_web_search_tool(max_results: int = 5) -> "BaseTool":
    """Return Tavily when API key is present, otherwise a retry-wrapped DuckDuckGo tool."""
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            return TavilySearchResults(
                max_results=max_results,
                tavily_api_key=tavily_key,
                description=(
                    "Search the internet for information. "
                    "Use for general questions or to find references."
                ),
            )
        except Exception as exc:
            logger.warning("Tavily unavailable, using DuckDuckGo: %s", exc)

    from langchain_community.tools import DuckDuckGoSearchRun
    return DuckDuckGoSearchRun(
        description=(
            "Search the internet for information. "
            "Use for general questions or to find references."
        )
    )


# ─────────────────────────────────────────────────────────────────────────────
# Tool 1 — General web search (retry-safe, Tavily primary or DDG with backoff)
# ─────────────────────────────────────────────────────────────────────────────

@tool
def web_search(query: str) -> str:
    """Search the internet for information about any topic.

    Use for general questions, current events, art topics, MetaSteps platform
    information, and any subject that benefits from live web search.
    All calls are protected by automatic retry with backoff on rate limits.

    Args:
        query: The question or topic to search for.

    Returns:
        Relevant web search results with titles, snippets, and sources.
    """
    try:
        return _search(query)
    except Exception as exc:
        logger.error("web_search failed: %s", exc)
        return f"Search failed: {exc}"


def get_web_search_tool() -> "BaseTool":
    """Return the retry-safe web_search tool instance."""
    return web_search


# ─────────────────────────────────────────────────────────────────────────────
# Tool 2 — Wikipedia
# ─────────────────────────────────────────────────────────────────────────────

def get_wikipedia_tool() -> WikipediaQueryRun:
    return WikipediaQueryRun(
        api_wrapper=WikipediaAPIWrapper(
            top_k_results=3,
            doc_content_chars_max=4000,
        ),
        description=(
            "Search Wikipedia for encyclopedic, factual information. "
            "Best for art history, famous artists, movements, and well-established techniques."
        ),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Tool 3 — Art tutorial & step-by-step guide search
# ─────────────────────────────────────────────────────────────────────────────

@tool
def search_art_tutorials(query: str) -> str:
    """Search the internet for art tutorials and step-by-step learning guides.

    Use this when a student wants to learn a specific art technique, needs
    a beginner guide, or asks "how do I …?" about any art-related topic.

    Args:
        query: The art skill or technique the student wants to learn.

    Returns:
        A list of relevant tutorials with titles, URLs, and summaries.
    """
    refined = f"step-by-step tutorial beginner guide {query} art"
    try:
        return _search(refined, max_results=6)
    except Exception as exc:
        logger.error("search_art_tutorials failed: %s", exc)
        return f"Search failed: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# Tool 4 — MetaSteps platform–specific search
# ─────────────────────────────────────────────────────────────────────────────

@tool
def search_metasteps_platform(query: str) -> str:
    """Search for help, guides, and tutorials specific to the MetaSteps platform.

    MetaSteps (metasteps.com) lets users create 3-D virtual art exhibitions and
    galleries online.  Use this tool whenever a student asks about:
    - Creating or editing a virtual exhibition on MetaSteps
    - Uploading artwork, 3-D objects, or videos
    - Sharing or publishing their gallery
    - Any MetaSteps feature, setting, or workflow

    Args:
        query: The MetaSteps feature or task the student needs help with.

    Returns:
        Relevant MetaSteps documentation, tutorials, and community answers.
    """
    refined = f"metasteps.com {query} tutorial guide how to virtual exhibition"
    try:
        return _search(refined, max_results=6)
    except Exception as exc:
        logger.error("search_metasteps_platform failed: %s", exc)
        return f"Search failed: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# Tool 5 — Art history & theory deep-dive
# ─────────────────────────────────────────────────────────────────────────────

@tool
def research_art_topic(query: str) -> str:
    """Perform a deep research search on an art history or theory topic.

    Use this for questions about art movements, famous artworks, art criticism,
    colour theory, composition rules, or art education curricula.

    Args:
        query: The art history or theory topic to research in depth.

    Returns:
        Multiple sources discussing the topic from academic / educational angles.
    """
    refined = f"{query} art history theory education academic explanation"
    try:
        return _search(refined, max_results=5)
    except Exception as exc:
        logger.error("research_art_topic failed: %s", exc)
        return f"Search failed: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# Tool — MetaSteps verified resource pages (direct, no search engine needed)
# ─────────────────────────────────────────────────────────────────────────────

# All pages confirmed from the live metasteps.com site (April 2026).
# These are the ONLY real metasteps.com paths — do NOT invent others.
_METASTEPS_PAGES: list[tuple[str, str, str]] = [
    # (title, url, space-separated keywords for relevance scoring)
    (
        "MetaSteps FAQs — Common Questions Answered",
        "https://metasteps.com/resources/faqs",
        "faq question general help support devices save slot publish share embed visitors "
        "district privacy security performance troubleshoot subscription plan credit feature "
        "advantage benefit overview what why how platform pythia ai",
    ),
    (
        "MetaSteps How-to Guides — All Guides",
        "https://metasteps.com/resources/guides",
        "guide tutorial how-to create design content publish share toolbar studio overview",
    ),
    (
        "Guide: Create Your 3D Space",
        "https://metasteps.com/resources/guides/create-3d-space",
        "create start build 3d space template no-code beginner",
    ),
    (
        "Guide: Design & Customize Your 3D Space",
        "https://metasteps.com/resources/guides/design-3d-space",
        "design customize decorate material wallpaper theme skybox prop style",
    ),
    (
        "Guide: Add Content & Interactivity",
        "https://metasteps.com/resources/guides/add-content-and-portals",
        "content upload image video 3d object portal interactive info point multimedia asset",
    ),
    (
        "Guide: Create Guided Paths",
        "https://metasteps.com/resources/guides/create-guided-paths",
        "guided path storytelling journey tour interactive walkthrough",
    ),
    (
        "Guide: Publish & Share Your Space",
        "https://metasteps.com/resources/guides/publish-3D-space",
        "publish share embed url link visitors audience republish",
    ),
    (
        "Guide: 3D Studio Toolbars",
        "https://metasteps.com/resources/guides/3d-builder-toolbar",
        "toolbar studio tool interface editor button menu builder",
    ),
    (
        "MetaSteps Glossary — Key Terms Defined",
        "https://metasteps.com/resources/glossary",
        "glossary term definition meaning word",
    ),
    (
        "Explore MetaSteps — Browse Public 3D Spaces",
        "https://metasteps.com/explore",
        "explore browse gallery exhibition virtual space example community showcase",
    ),
    (
        "MetaSteps Pricing & Plans",
        "https://metasteps.com/pricing",
        "pricing price plan subscription credit cost free paid business",
    ),
    (
        "MetaSteps YouTube — Video Tutorials & Demos",
        "https://www.youtube.com/@Metasteps",
        "youtube video tutorial demo walkthrough overview feature advantage benefit platform "
        "how-to guide introduction intro show explain",
    ),
]

_METASTEPS_PAGE_DESCRIPTIONS: dict[str, str] = {
    "https://metasteps.com/resources/faqs": (
        "Official answers to common questions about creating, managing, and sharing 3D spaces — "
        "covers features, devices, subscriptions, districts, privacy, and troubleshooting."
    ),
    "https://metasteps.com/resources/guides": (
        "All official how-to guides for building and publishing virtual 3D spaces with MetaSteps 3D Studio."
    ),
    "https://metasteps.com/resources/guides/create-3d-space": (
        "Step-by-step guide to starting a virtual 3D space from scratch or using a premade template."
    ),
    "https://metasteps.com/resources/guides/design-3d-space": (
        "How to design and personalise your 3D space with materials, wallpapers, themes, skyboxes, and props."
    ),
    "https://metasteps.com/resources/guides/add-content-and-portals": (
        "How to add images, videos, 3D objects, portals, and interactive info points to your space."
    ),
    "https://metasteps.com/resources/guides/create-guided-paths": (
        "How to transform your 3D space into a dynamic storytelling journey with guided visitor paths."
    ),
    "https://metasteps.com/resources/guides/publish-3D-space": (
        "How to publish and share your 3D space publicly or with a selected audience."
    ),
    "https://metasteps.com/resources/guides/3d-builder-toolbar": (
        "Overview of every toolbar in 3D Studio — the tools used to create, design, and add content."
    ),
    "https://metasteps.com/resources/glossary": (
        "Definitions of key terms used across the MetaSteps platform."
    ),
    "https://metasteps.com/explore": (
        "Browse and explore public 3D virtual exhibitions and spaces created by the MetaSteps community."
    ),
    "https://metasteps.com/pricing": (
        "Subscription plans, pricing details, credits, and the differences between free and paid tiers."
    ),
    "https://www.youtube.com/@Metasteps": (
        "Official MetaSteps YouTube channel with video tutorials, platform demos, and feature walkthroughs."
    ),
}

# Broad query words — when present, return ALL pages instead of filtering
_BROAD_KEYWORDS = {
    "feature", "features", "advantage", "advantages", "benefit", "benefits",
    "overview", "about", "what", "why", "platform", "general", "everything",
    "all", "introduction", "intro", "metasteps", "summary", "capabilities",
}


@tool
def get_metasteps_resource_pages(topic: str) -> str:
    """Return real, verified links from MetaSteps official resource pages.

    *** ALWAYS CALL THIS TOOL FIRST — before any search engine. ***

    This tool does NOT rely on search engines. It returns guaranteed-real
    MetaSteps page URLs confirmed to exist on the live site (April 2026):
      - https://metasteps.com/resources/faqs
      - https://metasteps.com/resources/guides  (and all sub-guide pages)
      - https://metasteps.com/resources/glossary
      - https://metasteps.com/explore
      - https://metasteps.com/pricing
      - https://www.youtube.com/@Metasteps  (official video channel)

    For broad topics (features, advantages, overview, what is MetaSteps),
    ALL pages are returned. For specific topics (upload, publish, pricing),
    the most relevant pages are returned plus FAQs and Guides root.

    Args:
        topic: The topic IN ENGLISH — used to select the most relevant pages.

    Returns:
        A formatted list of real MetaSteps page titles, URLs, and descriptions.
    """
    topic_words = set(topic.lower().split())
    is_broad = bool(topic_words & _BROAD_KEYWORDS) or len(topic_words) <= 2

    selected: list[tuple[str, str, str]] = []
    remainder: list[tuple[str, str, str]] = []
    for title, url, keywords in _METASTEPS_PAGES:
        kw_set = set(keywords.lower().split())
        if is_broad or bool(topic_words & kw_set):
            selected.append((title, url, keywords))
        else:
            remainder.append((title, url, keywords))

    # Always include FAQs, Guides root, and YouTube even if not keyword-matched
    core_urls = {
        "https://metasteps.com/resources/faqs",
        "https://metasteps.com/resources/guides",
        "https://www.youtube.com/@Metasteps",
    }
    selected_urls = {url for _, url, _ in selected}
    for title, url, kw in _METASTEPS_PAGES:
        if url in core_urls and url not in selected_urls:
            selected.insert(0, (title, url, kw))

    if not selected:
        selected = list(_METASTEPS_PAGES)

    lines = [f"Verified MetaSteps pages for: {topic}\n"]
    for title, url, _ in selected:
        desc = _METASTEPS_PAGE_DESCRIPTIONS.get(url, "Official MetaSteps page.")
        lines.append(f"Title: {title}\nURL: {url}\nDescription: {desc}")
    return "\n\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# Tool 6 — Links search tool (used exclusively by the Links Agent)
# ─────────────────────────────────────────────────────────────────────────────

def get_links_search_tool() -> "BaseTool":
    """Return Tavily or DuckDuckGoSearchResults for structured link results."""
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            return TavilySearchResults(
                max_results=8,
                tavily_api_key=tavily_key,
                description=(
                    "Search the internet and return structured results with titles, "
                    "URLs, and snippets. Use to find a list of relevant links."
                ),
            )
        except Exception as exc:
            logger.warning("Tavily unavailable for links tool: %s", exc)
    try:
        from langchain_community.tools import DuckDuckGoSearchResults
        return DuckDuckGoSearchResults(
            num_results=8,
            description=(
                "Search the internet and return structured results with titles, "
                "URLs, and snippets. Use to find a list of relevant links."
            ),
        )
    except Exception:
        return _build_web_search_tool(max_results=8)


@tool
def find_art_links(query: str) -> str:
    """Search the internet and return structured link results for an art topic.

    Returns a list of results with title, URL, and snippet so the user can
    browse directly to the most relevant sources. Prefer this over general
    search when the student explicitly wants a list of links.

    Args:
        query: The art topic, technique, or question to find links for.

    Returns:
        Structured search results containing titles, URLs, and descriptions.
    """
    try:
        return _search_links(query, max_results=8)
    except Exception as exc:
        logger.error("find_art_links failed: %s", exc)
        return f"Search failed: {exc}"


@tool
def find_metasteps_links(query: str) -> str:
    """Search for MetaSteps-related pages and return structured link results.

    *** CRITICAL: The `query` argument MUST always be written in ENGLISH. ***
    If the user wrote in Arabic or any other language, translate the query to
    English BEFORE calling this tool. Arabic queries return zero results.
    Example: do NOT pass "ميتاستيبس مميزات" — pass "metasteps features" instead.

    Runs TWO searches and combines them:
      1. site:metasteps.com <query>  — finds real pages on metasteps.com if they exist.
      2. "metasteps" <query>         — finds any content on the wider web that
                                       mentions MetaSteps: blogs, YouTube videos,
                                       reviews, tutorials, social posts.

    Use this tool for ANY user request about MetaSteps.

    Args:
        query: The feature, task, or topic IN ENGLISH to find MetaSteps links for.

    Returns:
        Combined structured search results (title, URL, snippet) related to MetaSteps.
    """
    results: list[str] = []

    # Search 1 — official metasteps.com pages (site: operator)
    try:
        official = _search_links(f"site:metasteps.com {query}", max_results=5)
        if official and "search failed" not in official.lower():
            results.append(f"[Official pages]\n{official}")
    except Exception as exc:
        logger.warning("find_metasteps_links (site:) failed: %s", exc)

    # Search 2 — any web content mentioning MetaSteps (blogs, YouTube, reviews)
    try:
        broader = _search_links(f"metasteps {query}", max_results=8)
        if broader and "search failed" not in broader.lower():
            results.append(f"[Web results]\n{broader}")
    except Exception as exc:
        logger.warning("find_metasteps_links (web) failed: %s", exc)

    if results:
        return "\n\n".join(results)

    return "No MetaSteps results found for this query."


# ─────────────────────────────────────────────────────────────────────────────
# Aggregate factory
# ─────────────────────────────────────────────────────────────────────────────

def get_all_tools() -> list["BaseTool"]:
    """Return every tool the agent should have access to."""
    tools: list[BaseTool] = []

    # Always add web search
    tools.append(get_web_search_tool())

    # Always add Wikipedia
    try:
        tools.append(get_wikipedia_tool())
    except Exception as exc:
        logger.warning("Wikipedia tool unavailable: %s", exc)

    # Domain-specific tools
    tools.extend([
        search_art_tutorials,
        search_metasteps_platform,
        research_art_topic,
    ])

    search_backend = "Tavily" if os.getenv("TAVILY_API_KEY") else "DuckDuckGo"
    logger.info("Search backend: %s | Loaded %d tools: %s", search_backend, len(tools), [t.name for t in tools])
    return tools
