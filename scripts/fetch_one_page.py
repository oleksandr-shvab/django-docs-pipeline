import requests
from bs4 import BeautifulSoup

URL = "https://docs.djangoproject.com/en/6.1/topics/db/queries/"
USER_AGENT = "devdocs-assistant learning project (personal, low rate)"  # как представиться сайту


def main() -> None:
    # 1. скачать
    # 2. проверить статус
    # 3. разобрать и найти article
    # 4. вывести h1 и число секций
    response = requests.get(URL, headers={"User-Agent": USER_AGENT}, timeout=10)
    print(f"Status code: {response.status_code}")
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    article = soup.find("article", id="docs-content")
    if article is None:
        raise SystemExit("Article not found")

    h1 = article.select_one("h1")
    sections = article.select("section[id^='s-']")

    print(f"H1: {h1.get_text().rstrip('¶').strip() if h1 else 'No H1 found'}")
    print(f"Number of sections: {len(sections)}")


if __name__ == "__main__":
    main()
