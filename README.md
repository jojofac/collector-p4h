# eparse

CLI for collecting pets4homes listings and filtering by seller signals (new accounts, inactive sellers, no ratings).

## Install

```bash
pip install -e ".[dev]"
```

## Usage

### Crawl listings from the last 24 hours

```bash
eparse crawl --since 24h --db data/pets.db
```

### Filter suspicious sellers

```bash
eparse filter --db data/pets.db \
  --published-within 24h \
  --seller-registered-within 7d
```

### Export to CSV

```bash
eparse export --db data/pets.db --format csv --output candidates.csv \
  --published-within 24h --no-seller-rating
```

### Use SOCKS5 proxy (GB egress)

```bash
eparse crawl --since 24h --db data/pets.db \
  --proxy "socks5://user:pass@host:port"
```

Change the `ssid` segment in the proxy URL to rotate IP.

## Options

| Command | Flag | Description |
|---------|------|-------------|
| `crawl` | `--since` | Collection window (default `24h`) |
| `crawl` | `--db` | SQLite path (default `eparse.db`) |
| `crawl` | `--proxy` | Optional SOCKS5 proxy URL |
| `crawl` | `--delay` | Seconds between requests (default `0.5`) |
| `crawl` | `--max-pages` | SERP page safety cap (default `50`) |
| `filter` | `--published-within` | Listing age filter |
| `filter` | `--seller-registered-within` | Seller registration window |
| `filter` | `--seller-inactive-before` | Min gap between `lastActive` and publish |
| `filter` | `--max-active-listings` | Max seller active listings |
| `filter` | `--no-seller-rating` | Sellers without reviews |
| `export` | `--format` | `csv` or `json` |
| `export` | `--output` | Output file path |

## Development

```bash
pytest
```

## Documented solutions

`docs/solutions/` — searchable learnings from past bugs and crawl integrations (YAML frontmatter: `module`, `tags`, `problem_type`). Relevant when implementing or debugging crawl, filter, or export behavior.

`CONCEPTS.md` — shared domain vocabulary (Listing, Seller, SERP, buildId, etc.) for orienting to the codebase.

## Manual smoke test

After install, run a live crawl (requires network):

```bash
eparse crawl --since 24h --db /tmp/pets-smoke.db --delay 0.5
eparse filter --db /tmp/pets-smoke.db --published-within 24h
```
