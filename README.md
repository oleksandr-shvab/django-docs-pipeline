# devdocs-assistant

Scrapes the Django 6.1 documentation (the models and database chapters), cleans it into pages, sections and code blocks, stores it in Postgres, and serves it through a read-only FastAPI API. A separate notebook covers classic feature engineering with scikit-learn and MLflow.

This is the data layer for later work: retrieval over these sections, an MCP server and agents.

## Stack

Python 3.15, uv, Scrapy, BeautifulSoup + lxml, SQLAlchemy 2.1, Alembic, Postgres 19 (pgvector image), FastAPI, Pydantic v2, pytest, ruff, mypy, Docker Compose, GitHub Actions. The notebook uses pandas, scikit-learn and MLflow.

## How it works

```text
docs.djangoproject.com ──Scrapy──▶ data/raw/pages.jsonl ──parse + clean──▶ Postgres ──▶ FastAPI
                                   (raw HTML, one line per page)          pages / sections / code_blocks
```

1. **Crawl** ([`scraper/django_docs_spider.py`](scraper/django_docs_spider.py)). The spider stays inside `/en/6.1/topics/db/` and `/en/6.1/ref/models/`. It obeys `robots.txt`, waits 1 s between requests, uses autothrottle and caches responses. Each page is saved with its canonical URL and raw HTML, so parsing can be re-run without downloading again.
2. **Parse** ([`parsing.py`](src/devdocs_assistant/parsing.py)). A pure function turns one HTML page into nested sections. Each code block is replaced with a `[[code:N]]` marker in the section text and stored separately with its language.
3. **Clean** ([`cleaning.py`](src/devdocs_assistant/cleaning.py)). Applies Unicode NFKC normalisation, collapses whitespace while keeping paragraph breaks, and counts words. The content hash is sha256 of the case-folded, whitespace-collapsed text.
4. **Load** ([`ingest.py`](src/devdocs_assistant/ingest.py)). Loading is idempotent, with one transaction per page:
   - a known URL with the same hash is left unchanged;
   - a known URL with a new hash has its sections replaced;
   - a new URL whose hash already exists under another URL is counted as a duplicate and skipped.
5. **Serve** ([`api/`](src/devdocs_assistant/api/)). The API is organised as routers, a repository layer and dependency injection for the session. Pagination uses a generic `Paginated[T]` response, and errors are JSON (`{"code", "message"}`).

## Quick start

Requires Docker and [uv](https://docs.astral.sh/uv/).

```bash
# 1. Postgres + API (migrations run when the API container starts)
docker compose up --build -d

# 2. Crawl the docs (about a minute; responses are cached in .scrapy/)
mkdir -p data/raw
uv run --group scrape scrapy runspider scraper/django_docs_spider.py \
  -O data/raw/pages.jsonl -s LOG_LEVEL=INFO

# 3. Load into Postgres (safe to run again)
uv run python -m devdocs_assistant.ingest data/raw/pages.jsonl

# 4. Query
curl http://localhost:8000/stats
```

Interactive API docs: http://localhost:8000/docs.

Without Docker for the API, apply migrations yourself with `uv run alembic upgrade head` and start the server with `uv run fastapi dev src/devdocs_assistant/api/main.py`. The database URLs come from `.env`; see [`.env.example`](.env.example).

## API

| Endpoint | Description |
|---|---|
| `GET /stats` | Counts of pages, sections and code blocks, and code blocks by language |
| `GET /pages` | Paginated page list. Filters: `doc_area` (`topics/db`, `ref/models`), `q` (case-insensitive title search, 2–200 chars), `limit` (1–100, default 20), `offset` |
| `GET /pages/{id}` | One page with its sections and code blocks, in document order; `404` if not found |

```bash
$ curl "http://localhost:8000/pages?q=select_related&limit=1"
{"total":3,"limit":1,"offset":0,"items":[{"id":7,"url":"https://docs.djangoproject.com/en/6.1/ref/models/querysets/","title":"QuerySet API reference","doc_area":"ref/models","word_count":16967}]}

$ curl http://localhost:8000/pages/9999
{"code":"page_not_found","message":"Page 9999 not found"}
```

## What was measured

**Crawl** (Scrapy stats):

| Metric | Value |
|---|---|
| Pages scraped (`item_scraped_count`) | 34 |
| Responses with status 200 | 35 (34 pages + `robots.txt`) |
| Links skipped as already seen (`dupefilter/filtered`) | 2 665 |

**Load:**

| Run | Read | Inserted | Unchanged | Duplicates |
|---|---|---|---|---|
| First | 34 | 32 | 0 | 2 |
| Second (same file) | 34 | 0 | 32 | 2 |

The 2 duplicates are the two start pages. Scrapy sends `start_urls` requests with `dont_filter=True`, so when the spider later finds a link to a start page, it downloads that page a second time. Deduplication at load time removes them; the crawler alone does not guarantee unique pages.

**Database:**

| Pages | Sections | Code blocks |
|---|---|---|
| 32 (18 `topics/db`, 14 `ref/models`) | 645 | 891 |

Code blocks by language: `pycon` 411, `default` 401, `sql` 48, `python` 17, `shell` 8, `html+django` 2, `pytb` 2, `text` 2.

**N+1 check:** `GET /pages/{id}` for the "Making queries" page (54 sections, 120 code blocks) takes 56 SQL queries with lazy loading and 3 with `selectinload`. A test pins the count at 3.

## Tests and CI

```bash
uv run pytest           # 43 tests; needs the devdocs_test database from docker compose
uv run ruff check . && uv run ruff format --check .
uv run mypy src
```

What the tests cover:

- **Parsing and cleaning:** run against an HTML fixture.
- **Ingest:** first run, re-run, and update of a changed page, against a real Postgres test database.
- **API:** goes through FastAPI's `TestClient` with the session dependency overridden.

[CI](.github/workflows/ci.yml) runs lint, format check, mypy and tests against a Postgres service container on every push and pull request.

## Feature engineering notebook

[`notebooks/features.ipynb`](notebooks/features.ipynb) explores the Titanic dataset (OpenML) with scikit-learn and logs every experiment to MLflow.

- **Leakage:** `boat` and `body` are dropped: they are only known after the disaster.
- **New features:** `title` (from `name`), `name_length`, `has_cabin`, `family_size`.
- **Preprocessing:** one `ColumnTransformer` inside a `Pipeline`: median imputation with missing indicators and scaling for numbers, most-frequent imputation and one-hot encoding for categories. It is fitted on the training split only.
- **Split:** stratified 80/20, `random_state=42`. All runs use the same test set.

| Run | Accuracy | ROC AUC |
|---|---|---|
| Baseline (always "did not survive") | 0.618 | 0.500 |
| LogisticRegression + `StandardScaler` | **0.832** | **0.884** |
| LogisticRegression + `RobustScaler` | **0.832** | **0.884** |
| LogisticRegression + `TargetEncoder` for `title` | 0.809 | 0.875 |
| RandomForest, no scaling | 0.813 | 0.863 |
| LogisticRegression + TF-IDF on `name` | **0.832** | 0.880 |

Findings:

- **Scaler:** the choice made no difference for logistic regression on this data.
- **Target encoding:** it loses information on a feature with only 5 categories, where one-hot keeps a separate weight for each.
- **RandomForest with default settings:** it overfits a small, mostly linear dataset.
- **TF-IDF on names:** it adds nothing. The useful part, the title, is already a feature. The remaining words are surnames, which the model can only memorise.

![MLflow: comparing the five runs](docs/images/mlflow-compare.png)

To run the notebook and the MLflow UI:

```bash
uv run --group ml jupyter lab
uv run --group ml mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
```

## Project layout

```text
scraper/               Scrapy spider
scripts/               one-page fetch with requests + BeautifulSoup
src/devdocs_assistant/
  parsing.py           HTML → sections and code blocks
  cleaning.py          normalisation, content hash, word count
  ingest.py            idempotent JSONL → Postgres loader
  models.py            SQLAlchemy models: Page, Section, CodeBlock
  repositories.py      queries used by the API
  api/                 FastAPI app, routers, schemas, dependencies, errors
migrations/            Alembic
notebooks/             feature engineering + MLflow
tests/                 pytest
```
