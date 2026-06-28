---
date: 2026-06-23
type: feat
topic: marketplace-listings-collector
origin: docs/brainstorms/2026-06-23-marketplace-listings-collector-requirements.md
---

# feat: Marketplace Listings Collector (pets4homes v1)

## Summary

Greenfield Python CLI (`eparse`) с SQLite для сбора объявлений pets4homes `sale/pets`, upsert без истории и фильтрации по сигналам продавца. Три команды: `crawl`, `filter`, `export`.

---

## Problem Frame

Аналитику нужен воспроизводимый суточный срез объявлений с метаданными продавца, чтобы выявлять листинги от новых, давно неактивных и безрейтинговых аккаунтов. Данные разнесены между SERP и detail API; ручной сбор не масштабируется. (see origin: `docs/brainstorms/2026-06-23-marketplace-listings-collector-requirements.md`)

---

## Requirements

Перенос из origin; реализация должна удовлетворять всем пунктам.

**Сбор**

- R1. `crawl` пагинирует SERP `sale/pets` от новых к старым.
- R2. Crawl останавливается, когда oldest `publishedAt` на странице выходит за `--since` (default 24h). **Superseded in implementation** — see [SERP crawl stop conditions](../solutions/logic-errors/pets4homes-serp-crawl-premature-stop.md): pagination now runs to `--max-pages`; time window filters individual listings only.
- R3. Для каждого объявления в окне — запрос listing detail и сохранение блока `user`.
- R4. Включать regular и boosted с SERP.
- R5. Кэшировать `user` по `user.id` в рамках одного crawl.
- R6. Авто-discovery `buildId` при старте.

**Хранение**

- R7. Локальная SQLite, путь настраивается.
- R8. Upsert по `listing.id` и `user.id`.
- R9. Без истории изменений.

**Фильтрация**

- R10. `filter` по окнам `publishedAt`, `user.createdAt`, неактивности `lastActive`, `activeListingsCount`, отсутствию рейтинга.
- R11. Пороги через CLI-флаги.
- R12. `export` в CSV или JSON.

**Сеть**

- R13. Опциональный SOCKS5-прокси.
- R14. Лог прогресса crawl.
- R15. Ошибка отдельного listing — лог и continue.

---

## Key Technical Decisions

- **KTD1 — Stack: Python 3.11+, Typer, httpx, stdlib sqlite3:** Typer даёт `--help` из коробки; httpx поддерживает async/sync и SOCKS5 через `httpx[socks]`; sqlite3 без ORM — меньше carrying cost для одноразовых запусков.
- **KTD2 — buildId discovery из HTML главной:** GET `https://www.pets4homes.co.uk/sale/pets/`, regex `"buildId":"([^"]+)"` в ответе. Fallback: поиск в `__NEXT_DATA__` script. Решает OQ1.
- **KTD3 — Нормализованная схема SQLite (`sellers` + `listings`):** JOIN при filter-запросах; `listings.seller_id` FK. JSON-поля (`attributes`, `verifications`) — TEXT JSON для гибкости. Решает OQ3.
- **KTD4 — Seller data только из listing detail:** Один HTTP-запрос на объявление; блок `user` из detail upsert в `sellers`. User profile API не вызывается (see origin Key Decisions).
- **KTD5 — Rate limit: 0.5s delay между запросами, configurable `--delay`:** Консервативный default для одноразовых запусков; уточняется эмпирически. Решает OQ2.
- **KTD6 — Thin `MarketplaceSource` protocol:** Абстракция `discover_build_id()`, `fetch_serp_page()`, `fetch_listing_detail()`; v1 реализация только `Pets4HomesSource`. Без plugin registry.
- **KTD7 — Тесты на recorded JSON fixtures:** Без live HTTP в CI; fixtures из реальных ответов API (anonymized).

---

## High-Level Technical Design

```mermaid
flowchart TB
  subgraph CLI
    crawl[crawl]
    filter[filter]
    export[export]
  end

  subgraph Core
    src[Pets4HomesSource]
    http[HttpClient]
    repo[Repository]
    db[(SQLite)]
  end

  crawl --> src
  crawl --> repo
  src --> http
  repo --> db
  filter --> repo
  export --> repo

  http -->|SERP + detail JSON| P4H[pets4homes.co.uk]
```

**Crawl sequence**

```mermaid
sequenceDiagram
  participant C as crawl
  participant S as Pets4HomesSource
  participant R as Repository

  C->>S: discover_build_id()
  loop SERP pages until cutoff
    C->>S: fetch_serp_page(n)
    S-->>C: regular + boosted listings
    loop each listing in window
      C->>S: fetch_listing_detail(slug)
      S-->>C: listing + user block
      C->>R: upsert_seller(user)
      C->>R: upsert_listing(listing)
    end
  end
```

---

## Output Structure

```text
pyproject.toml
README.md
src/eparse/
  __init__.py
  cli.py
  config.py
  http.py
  db/
    schema.py
    repository.py
  models/
    listing.py
    seller.py
  sources/
    base.py
    pets4homes.py
  commands/
    crawl.py
    filter.py
    export.py
tests/
  conftest.py
  fixtures/
    serp_page1.json
    listing_detail.json
  test_build_id.py
  test_repository.py
  test_crawl.py
  test_filter.py
  test_export.py
```

---

## Implementation Units

### U1. Project scaffold and CLI entrypoint

**Goal:** Устанавливаемый пакет `eparse` с Typer-приложением и заглушками команд.

**Requirements:** R7, R11 (структура CLI).

**Dependencies:** None.

**Files:**
- `pyproject.toml`
- `README.md`
- `src/eparse/__init__.py`
- `src/eparse/cli.py`
- `src/eparse/config.py`

**Approach:** `pyproject.toml` с `[project.scripts] eparse = "eparse.cli:app"`. Dependencies: `typer>=0.12`, `httpx[socks]>=0.27`, `rich` (progress/logging). `config.py` — dataclass `Settings` с полями `db_path`, `proxy_url`, `request_delay`, `user_agent`. Команды `crawl`, `filter`, `export` зарегистрированы, пока выводят "not implemented".

**Patterns to follow:** Стандартная src-layout для Python packages.

**Test scenarios:**
- Happy path: `eparse --help` exits 0 и показывает три команды.
- Edge case: неизвестная подкоманда — non-zero exit.

**Verification:** `pip install -e .` и `eparse --help` работают.

---

### U2. SQLite schema and repository

**Goal:** Схема БД и upsert-операции для sellers и listings.

**Requirements:** R7, R8, R9.

**Dependencies:** U1.

**Files:**
- `src/eparse/db/schema.py`
- `src/eparse/db/repository.py`
- `src/eparse/models/listing.py`
- `src/eparse/models/seller.py`
- `tests/test_repository.py`

**Approach:**

Таблица `sellers`:
- `id` TEXT PK (user UUID)
- `created_at`, `last_active` ISO timestamps
- `active_listings_count`, `seller_reviews_count`, `seller_reviews_avg` nullable
- `user_type`, `is_identity_verified`
- `verifications_json` TEXT
- `raw_json` TEXT (полный блок user)
- `updated_at` TEXT

Таблица `listings`:
- `id` TEXT PK
- `seller_id` TEXT FK → sellers
- `slug`, `published_at`, `status`, `category`
- `title`, `price_amount`, `price_currency`
- `location_json`, `attributes_json`, `raw_json`
- `updated_at` TEXT

`Repository.upsert_seller()`, `Repository.upsert_listing()`, `Repository.init_db()`.

**Test scenarios:**
- Covers AE5: upsert listing twice — одна запись, обновлённые поля.
- Happy path: insert seller + listing, query back.
- Edge case: upsert seller с null `seller_reviews_count`.
- Integration: FK constraint — listing без seller fails или auto-create policy (выбрать: crawl всегда upsert seller first).

**Verification:** `pytest tests/test_repository.py` green.

---

### U3. HTTP client, proxy, and buildId discovery

**Goal:** HTTP-слой с SOCKS5 и авто-discovery buildId.

**Requirements:** R6, R13, KTD2.

**Dependencies:** U1.

**Files:**
- `src/eparse/http.py`
- `src/eparse/sources/base.py`
- `src/eparse/sources/pets4homes.py` (partial — discovery + URL builders)
- `tests/fixtures/homepage_snippet.html`
- `tests/test_build_id.py`

**Approach:** `HttpClient` оборачивает `httpx.Client` с optional `proxy` из settings. `Pets4HomesSource.discover_build_id()` — GET sale/pets page, parse buildId. URL builders: `serp_url(build_id, page)`, `detail_url(build_id, slug)`. Default User-Agent браузерный.

**Test scenarios:**
- Happy path: fixture HTML → correct buildId extracted.
- Edge case: buildId not found → raised `BuildIdNotFoundError` с понятным сообщением.
- Happy path: proxy URL passed to httpx client (mock transport).

**Verification:** Unit tests pass без сети.

---

### U4. SERP pagination and crawl orchestration

**Goal:** Пагинация SERP с остановкой по `--since` и объединением regular + boosted.

**Requirements:** R1, R2, R4, R14.

**Dependencies:** U2, U3.

**Files:**
- `src/eparse/sources/pets4homes.py` (complete SERP parsing)
- `src/eparse/commands/crawl.py` (SERP loop)
- `tests/fixtures/serp_page1.json`
- `tests/test_crawl.py` (SERP portion)

**Approach:** `parse_serp_response(json)` → list of `{id, slug, published_at, user_id, is_boosted}`. Crawl loop: increment page until `min(published_at on page) < cutoff` OR empty page. Dedupe listings по `id` внутри страницы (boosted может пересекаться). Лог: page N, count in window, stop reason.

**Test scenarios:**
- Covers AE1 (partial): fixture page — только listings в окне 24h отбираются.
- Edge case: пустая страница — graceful stop.
- Edge case: boosted + regular на одной странице — оба типа в результате.

**Verification:** SERP parsing tests green; manual smoke `crawl --since 24h` against live API (document in README).

---

### U5. Listing detail fetch, seller cache, full crawl pipeline

**Goal:** Завершить crawl: detail fetch, seller cache, upsert, error resilience.

**Requirements:** R3, R5, R15, F1, F3.

**Dependencies:** U4.

**Files:**
- `src/eparse/commands/crawl.py` (complete)
- `src/eparse/sources/pets4homes.py` (detail parsing)
- `tests/fixtures/listing_detail.json`
- `tests/test_crawl.py` (full pipeline with mocks)

**Approach:** In-memory `set`/`dict` `seen_seller_ids` per run — seller block берётся из detail response. При ошибке detail — log warning, append to `failed_slugs` list в итоговом summary. `--delay` sleep между запросами.

**Test scenarios:**
- Covers AE4: два listing same seller — один detail fetch (mock call count).
- Covers AE5: повторный crawl обновляет price.
- Error path: detail 404 — crawl continues, failed logged.
- Integration: mock SERP 2 listings + mock details → 2 rows in DB.

**Verification:** Full crawl integration test with mocked HTTP; manual 24h run populates DB.

---

### U6. Filter and export commands

**Goal:** SQL-фильтрация и экспорт результатов.

**Requirements:** R10, R11, R12, F2.

**Dependencies:** U2.

**Files:**
- `src/eparse/commands/filter.py`
- `src/eparse/commands/export.py`
- `tests/test_filter.py`
- `tests/test_export.py`

**Approach:**

Filter flags (все optional, комбинируются AND):
- `--published-within` (duration, e.g. `24h`, `7d`)
- `--seller-registered-within`
- `--seller-inactive-before` (duration before listing publish or now)
- `--max-active-listings` (int)
- `--no-seller-rating` (flag)

Query: JOIN listings + sellers. Output: table to stdout (rich) или передать в export.

`export --format csv|json --output path` читает последний filter result или принимает те же filter flags.

**Test scenarios:**
- Covers AE2: filter new sellers — correct subset.
- Covers AE3: `--no-seller-rating` excludes rated sellers.
- Edge case: no matches — empty output, exit 0.
- Export: CSV headers match columns; JSON valid array.

**Verification:** Filter/export tests green against seeded test DB.

---

### U7. Documentation and live smoke checklist

**Goal:** README с примерами первого запуска и proxy config.

**Requirements:** R11, R13, R14.

**Dependencies:** U5, U6.

**Files:**
- `README.md`

**Approach:** Примеры:

```bash
eparse crawl --since 24h --db data/pets.db
eparse filter --db data/pets.db --published-within 24h --seller-registered-within 7d
eparse export --db data/pets.db --format csv --output candidates.csv \
  --published-within 24h --no-seller-rating
eparse crawl --proxy socks5://user:pass@host:port --since 24h
```

Test expectation: none — documentation only.

**Verification:** README examples copy-pasteable; first live run documented as manual step.

---

## Scope Boundaries

**Deferred for later** (from origin, unchanged)

- Другие площадки (кроме protocol в `sources/base.py`).
- User profile API `/user/{slug}-{id}.json`.
- История изменений, scheduler, web UI.
- Сбор по отдельным breeds/categories.

**Deferred to Follow-Up Work**

- Retry с exponential backoff для failed listings.
- Parallel detail fetch (async httpx) — только если crawl слишком медленный.
- Config file (YAML/TOML) вместо только CLI flags.

**Outside this product's identity** (from origin)

- Автоскоринг мошенничества.
- Публикация от имени пользователя на площадке.

---

## Risks & Dependencies

| Risk | Mitigation |
|---|---|
| `buildId` меняется при деплое Next.js | Discovery на каждый crawl (KTD2) |
| Boosted listings нарушают строгую сортировку по дате | Stop condition: oldest on page < cutoff, не oldest in window only |
| Rate limiting / IP block | Configurable delay; optional GB SOCKS5 proxy |
| Schema drift в API JSON | `raw_json` columns; parsing tolerant to missing fields |
| Listing detail без slug в SERP edge cases | Skip + log; slug always present in verified API responses |

---

## Open Questions

**Deferred to Implementation**

- OI1. Точный default `--delay` после первого live crawl (start 0.5s).
- OI2. Нужен ли `--max-pages` safety cap для crawl (рекомендация: default 50).

---

## Sources & Research

- Origin: `docs/brainstorms/2026-06-23-marketplace-listings-collector-requirements.md`
- Live API verification (2026-06-23): SERP and detail endpoints documented in origin Sources section
- Greenfield repo: no existing patterns to follow

## Related solutions

- [Pets4Homes SERP crawl premature stop](../solutions/logic-errors/pets4homes-serp-crawl-premature-stop.md) — post-implementation learnings on pagination stop conditions, empty SERP gaps, buildId refresh, and parallel proxy crawl
