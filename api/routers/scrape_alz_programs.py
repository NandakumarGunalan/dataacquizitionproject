"""
Goal of the script
We wanted to see what Alzheimer’s Association programs (like support groups and education workshops) are available in each state, and summarize them into a clean CSV file.
Step 1: Get chapter links- The official Alzheimer’s site has a “chapter search” page. We used Playwright to automatically open that page, select each state, and collect the links for its local chapter sites.
Step 2: Crawl chapter websites- For each state’s chapter link, we crawl a handful of pages (max 8 per state, so it runs fast and doesn’t
overload the site). While crawling, we only follow links that stay inside that chapter’s part of the website.
Step 3: Count keywords- On each page, we scan both the text and the links for keywords like “support group,
” “education,” “workshop,” or “training.” We keep a running count of how often these show up.
Step 4: Save progress as we go- After finishing each state, the script writes the results into a CSV so if it crashes
or we stop early, we don’t lose everything.
Step 5: Final output
The CSV has one row per state, with columns for support group mentions, education mentions, total programs, whether programs exist (Y/N), and how many pages we crawled.

Output: data_clean/alz_program_access.csv
Columns: state_name, chapter_url, support_groups_count, education_count, total_programs, has_programs, pages_crawled
"""

import os
import re
import asyncio
import logging
import collections
import httpx
from urllib.parse import urlparse, urljoin
from typing import List, Tuple, Set
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from playwright.async_api import async_playwright
from fastapi import APIRouter
import pandas as pd
import urllib.robotparser as robotparser

BASE_URL = "https://www.alz.org/chapter-search"
router = APIRouter(prefix="/scrape_alz_programs", tags=["scrape_alz_programs"])


@router.get("/chapters")
async def scrape_chapters_by_state():
    """Scrape url for all chapters in each state"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(BASE_URL)

        await page.wait_for_selector("select[name='state']")

        states = await page.locator("select[name='state'] option").all()
        state_options = []
        for opt in states:
            value = await opt.get_attribute("value")
            text = await opt.inner_text()
            if value and value.strip():
                state_options.append((text.strip(), value.strip()))

        all_links = {}  # state_name -> list of chapter URLs

        for state_name, state_value in state_options:
            print(f"Scraping chapters for: {state_name}")
            await page.select_option("select[name='state']", state_value)

            await page.wait_for_timeout(2000)

            link_elements = await page.locator(
                ".chapter-picker__results__item > a"
            ).all()
            links = []
            for le in link_elements:
                href = await le.get_attribute("href")
                if href:
                    if href.startswith("/"):
                        href = f"https://www.alz.org{href}"
                    if href.find("?") != -1:
                        href = href[: href.find("?")]
                    links.append(href)
            all_links[state_name] = links
        await browser.close()
    return {"links": all_links}


# ------------ CONFIG ------------
UA = "USF-MSDS692-DA/1.0 (student project)"
HDR = {"User-Agent": UA}
REQ_TIMEOUT = 20
DELAY = 1
RETRIES = 3
MAX_PAGES_PER_STATE = 8
MAX_LINKS_PER_PAGE = 30

# keyword patterns to count
RE_SUPPORT = re.compile(r"\bsupport\s+group\b|\bcaregiver\s+support\b", re.I)
RE_EDU = re.compile(
    r"\beducation(al)?\b|\bworkshop(s)?\b|\bclass(es)?\b|\btraining(s)?\b", re.I
)

# states list
STATES = [
    ("AL", "Alabama"),
    ("AK", "Alaska"),
    ("AZ", "Arizona"),
    ("AR", "Arkansas"),
    ("CA", "California"),
    ("CO", "Colorado"),
    ("CT", "Connecticut"),
    ("DE", "Delaware"),
    ("DC", "District of Columbia"),
    ("FL", "Florida"),
    ("GA", "Georgia"),
    ("HI", "Hawaii"),
    ("ID", "Idaho"),
    ("IL", "Illinois"),
    ("IN", "Indiana"),
    ("IA", "Iowa"),
    ("KS", "Kansas"),
    ("KY", "Kentucky"),
    ("LA", "Louisiana"),
    ("ME", "Maine"),
    ("MD", "Maryland"),
    ("MA", "Massachusetts"),
    ("MI", "Michigan"),
    ("MN", "Minnesota"),
    ("MS", "Mississippi"),
    ("MO", "Missouri"),
    ("MT", "Montana"),
    ("NE", "Nebraska"),
    ("NV", "Nevada"),
    ("NH", "New Hampshire"),
    ("NJ", "New Jersey"),
    ("NM", "New Mexico"),
    ("NY", "New York"),
    ("NC", "North Carolina"),
    ("ND", "North Dakota"),
    ("OH", "Ohio"),
    ("OK", "Oklahoma"),
    ("OR", "Oregon"),
    ("PA", "Pennsylvania"),
    ("RI", "Rhode Island"),
    ("SC", "South Carolina"),
    ("SD", "South Dakota"),
    ("TN", "Tennessee"),
    ("TX", "Texas"),
    ("UT", "Utah"),
    ("VT", "Vermont"),
    ("VA", "Virginia"),
    ("WA", "Washington"),
    ("WV", "West Virginia"),
    ("WI", "Wisconsin"),
    ("WY", "Wyoming"),
]

# LOGGING + FOLDERS
os.makedirs("logs", exist_ok=True)
os.makedirs("data_raw/alz", exist_ok=True)
# os.makedirs("data_clean", exist_ok=True)

logging.basicConfig(
    filename="/var/log/api.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


async def ts():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# NET HELPERS
async def robots_ok(url: str) -> bool:
    p = urlparse(url)
    rp = robotparser.RobotFileParser()
    try:
        rp.set_url(f"{p.scheme}://{p.netloc}/robots.txt")
        rp.read()
        return rp.can_fetch(UA, url)
    except Exception:
        return True


async def get(url: str, semaphore, client) -> str:
    if not await robots_ok(url):
        logging.warning("robots.txt disallows %s", url)
        return ""
    for i in range(RETRIES):
        try:
            async with semaphore:
                r = await client.get(url, headers=HDR, timeout=REQ_TIMEOUT)
                if r.status_code in (429, 500, 502, 503, 504):
                    logging.warning(
                        "Transient %s on %s (try %d)", r.status_code, url, i + 1
                    )
                    await asyncio.sleep(3**i)
                    continue
                if r.status_code == 404:
                    # don't retry 404s; just skip
                    return ""
                r.raise_for_status()
                await asyncio.sleep(DELAY)
                return r.text
        except httpx.HTTPError as e:
            logging.warning("GET error %s on %s (try %d)", e, url, i + 1)
            await asyncio.sleep(3**i)
    return ""


async def same_chapter_scope(root: str, link: str) -> bool:
    """Limit crawl to same host and same first path segment as the chapter root."""
    pr = urlparse(root)
    pl = urlparse(link)
    if pr.netloc != pl.netloc:
        return False
    root_seg = (pr.path.strip("/").split("/") or [""])[0]
    link_seg = (pl.path.strip("/").split("/") or [""])[0]
    return root_seg == link_seg


async def extract_links(root: str, html: str) -> List[str]:
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.select("a[href]"):
        href = a["href"].strip()
        if href.startswith("#"):  # skip in-page
            continue
        if href.find("?") != -1:
            href = href[: href.find("?")]
        full = urljoin(root, href)
        if await same_chapter_scope(root, full):
            links.append(full)
        if len(links) >= MAX_LINKS_PER_PAGE:
            break
    return list(dict.fromkeys(links))


async def count_in_text_and_links(html: str) -> Tuple[int, int]:
    soup = BeautifulSoup(html, "lxml")
    sup = edu = 0
    # text blocks
    for el in soup.select("article, section, div, li, p, h2, h3"):
        t = el.get_text(" ", strip=True)
        if not t:
            continue
        if RE_SUPPORT.search(t):
            sup += 1
        if RE_EDU.search(t):
            edu += 1
    # link text
    for a in soup.select("a[href]"):
        t = a.get_text(" ", strip=True)
        if RE_SUPPORT.search(t):
            sup += 1
        if RE_EDU.search(t):
            edu += 1
    return sup, edu


async def crawl_chapter(root: str) -> Tuple[int, int, int]:
    """BFS crawl within chapter scope up to MAX_PAGES_PER_STATE pages."""
    parsed = urlparse(root)
    slug = (parsed.path.strip("/").split("/") or ["root"])[0]
    rawdir = os.path.join("data_raw", "alz", slug)
    os.makedirs(rawdir, exist_ok=True)

    visited: Set[str] = set()
    q = collections.deque([root])
    pages = 0
    tot_sup = 0
    tot_edu = 0
    stamp = await ts()
    semaphore = asyncio.BoundedSemaphore(20)
    while q and pages < MAX_PAGES_PER_STATE:
        url = q.popleft()
        if url in visited:
            continue
        visited.add(url)
        async with httpx.AsyncClient() as client:
            html = await get(url, semaphore, client)
            await asyncio.sleep(DELAY)
        if not html:
            continue
        pages += 1
        # save raw
        with open(
            os.path.join(rawdir, f"{stamp}_{pages}.html"), "w", encoding="utf-8"
        ) as f:
            f.write(html)
        s, e = await count_in_text_and_links(html)
        tot_sup += s
        tot_edu += e

        # queue next links from this page
        for nxt in await extract_links(root, html):
            if nxt not in visited:
                q.append(nxt)

    return tot_sup, tot_edu, pages


async def scrape_state_programs(state_to_urls, i, name):
    logging.info("(%d/%d) %s", i, len(STATES), name)
    roots = state_to_urls.get(name, [])
    sup_sum = edu_sum = pages_sum = 0
    first_ok_root = ""
    semaphore = asyncio.BoundedSemaphore(20)
    for r in roots:
        async with httpx.AsyncClient() as client:
            html = await get(r, semaphore, client)
            await asyncio.sleep(DELAY)
        if not html:
            continue
        first_ok_root = first_ok_root or r
        chapter = await crawl_chapter(r)
        s, e, p = chapter
        sup_sum += s
        edu_sum += e
        pages_sum += p

    return dict(
        state_name=name,
        chapter_url=first_ok_root,
        support_groups_count=sup_sum,
        education_count=edu_sum,
        total_programs=sup_sum + edu_sum,
        has_programs="Y" if (sup_sum + edu_sum) > 0 else "N",
        pages_crawled=pages_sum,
    )


@router.put("/")
async def scrape_alz_programs():
    state_to_urls = await scrape_chapters_by_state()
    task = [
        scrape_state_programs(state_to_urls["links"], i, name)
        for i, (abbr, name) in enumerate(STATES, start=1)
    ]
    rows = await asyncio.gather(*task)
    df = pd.DataFrame(rows)
    if df.empty:
        return {"message": "No data to write"}
    agg = df.groupby("state_name", as_index=False).agg(
        {
            "chapter_url": "first",
            "support_groups_count": "sum",
            "education_count": "sum",
            "total_programs": "sum",
            "pages_crawled": "sum",
        }
    )
    agg["has_programs"] = agg["total_programs"].gt(0).map({True: "Y", False: "N"})
    agg.to_csv("data_clean/alz_program_access.csv", index=False)
    logging.info(f"Wrote ({len(agg)})")
    return {"message": f"Wrote ({len(agg)}) to data_clean/alz_program_access.csv"}
