from datetime import UTC, datetime
from urllib.parse import urldefrag

import scrapy


ALLOWED_PREFIXES = (
    "https://docs.djangoproject.com/en/6.1/topics/db/",
    "https://docs.djangoproject.com/en/6.1/ref/models/",
)


class DjangoDocsSpider(scrapy.Spider):
    name = "django_docs"
    allowed_domains = ["docs.djangoproject.com"]
    start_urls = list(ALLOWED_PREFIXES)

    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "DOWNLOAD_DELAY": 1.0,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 2,
        "AUTOTHROTTLE_ENABLED": True,
        "AUTOTHROTTLE_START_DELAY": 1.0,
        "AUTOTHROTTLE_MAX_DELAY": 10.0,
        "HTTPCACHE_ENABLED": True,
        "USER_AGENT": "devdocs-assistant leaning project (personal, low rate)",
        "FEED_EXPORT_ENCODING": "utf-8",
    }

    def parse(self, response):
        canonical_url = response.css('link[rel="canonical"]::attr(href)').get() or response.url
        yield {
            "url": canonical_url,
            "title": response.css("article#docs-content h1::text").get(default="").strip(),
            "html": response.text,
            "fetched_at": datetime.now(UTC).isoformat(),
        }
        for href in response.css("article#docs-content a::attr(href)").getall():
            absolute_url, _fragment = urldefrag(response.urljoin(href))
            if absolute_url.startswith(ALLOWED_PREFIXES):
                yield scrapy.Request(absolute_url, callback=self.parse)
