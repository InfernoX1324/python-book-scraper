import asyncio
import aiohttp
import csv
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE_URL = "https://books.toscrape.com/catalogue/page-{}.html"
SITE_URL = "https://books.toscrape.com/"

MAX_RETRIES = 3
CONCURRENT_REQUESTS = 5

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}


rating_map = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5
}


def get_total_pages(html):
    """Detect total number of pages"""

    soup = BeautifulSoup(html, "html.parser")
    pager = soup.find("li", class_="current").text.strip()

    total_pages = int(pager.split("of")[-1])

    return total_pages


async def fetch(session, url):
    """Fetch page with retry logic"""

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            async with session.get(url, headers=HEADERS, timeout=10) as response:
                response.raise_for_status()
                return await response.text()

        except Exception as e:

            print(f"Attempt {attempt} failed for {url}: {e}")

            if attempt == MAX_RETRIES:
                print(f"Skipping {url}")
                return None

            await asyncio.sleep(2)


def parse_books(html):
    """Extract book data"""

    soup = BeautifulSoup(html, "html.parser")

    books = []

    items = soup.find_all("article", class_="product_pod")

    for item in items:

        name = item.h3.a["title"]

        price = item.find("p", class_="price_color").text.strip()

        rating_text = item.find("p", class_="star-rating")["class"][1]
        rating = rating_map.get(rating_text, 0)

        stock = item.find("p", class_="instock availability").text.strip()

        relative_link = item.h3.a["href"]
        link = urljoin(SITE_URL, "catalogue/" + relative_link.replace("../", ""))

        books.append({
            "name": name,
            "price": price,
            "rating": rating,
            "stock": stock,
            "link": link
        })

    return books


async def scrape_page(semaphore, session, page):
    """Scrape a single page"""

    url = BASE_URL.format(page)

    async with semaphore:

        html = await fetch(session, url)

        if not html:
            return []

        print(f"Scraped page {page}")

        return parse_books(html)


def save_csv(data):
    """Save scraped data to CSV"""

    with open("books.csv", "w", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=["name", "price", "rating", "stock", "link"]
        )

        writer.writeheader()
        writer.writerows(data)

    print(f"\nSaved {len(data)} books to books.csv")


async def main():

    semaphore = asyncio.Semaphore(CONCURRENT_REQUESTS)

    async with aiohttp.ClientSession() as session:

        first_html = await fetch(session, BASE_URL.format(1))

        if not first_html:
            print("Failed to fetch first page")
            return

        total_pages = get_total_pages(first_html)

        print(f"Total pages detected: {total_pages}")

        tasks = [
            scrape_page(semaphore, session, page)
            for page in range(1, total_pages + 1)
        ]

        results = await asyncio.gather(*tasks)

        books = []

        for page_books in results:
            books.extend(page_books)

        save_csv(books)


if __name__ == "__main__":
    asyncio.run(main())