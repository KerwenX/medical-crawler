# Medical Crawler Framework

<p align="center">
  <strong>通用 Crawl Framework + 站点插件</strong><br>
  <em>High-performance Chinese medical data crawler with plugin-based site architecture</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/tests-220%20passed-green.svg" alt="220 tests passed">
  <img src="https://img.shields.io/badge/license-MIT-yellow.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/sites-4-orange.svg" alt="4 target sites">
</p>

---

Extracts structured medical entities from 4 major Chinese healthcare websites using Playwright-based browser automation with plugin-style site adapters. Outputs JSONL, CSV, and relation triples with full provenance tracking.

## Entity Model

The crawler extracts 7 core entity types plus inter-entity relations:

| Entity | `standard_name` source | Dedup Strategy |
|---|---|---|
| **Disease**（疾病） | Disease detail page `<h1>` | `standard_name + aliases` |
| **Symptom**（症状） | Symptom detail page `<h1>` | `standard_name + aliases` |
| **Drug**（药品） | Drug detail page `<h1>` | `standard_name + aliases` |
| **Check**（检查） | Disease page embedded check sections | `standard_name + aliases` |
| **Treatment**（治疗） | Disease page embedded treatment sections | `standard_name + aliases` |
| **Doctor**（医生） | Doctor profile page name | `name + hospital` |
| **Public QA**（公开问诊） | Q&A page title | URL dedup only |
| **Relation**（关系） | `(subject, predicate, object)` triples | Independent output entity |

## Design Principles

- **Authenticity**（真实） — source data preserved verbatim; no terminology normalization, synonym merging, or rewriting
- **Completeness**（有效） — no privacy redaction applied; all source fields retained unmodified
- **Authority**（权威） — every record traceable to its exact source URL; no inferred or fabricated data
- **Collection Only**（只收集不修改） — the crawler collects data, never makes semantic judgments or modifications to medical content

## Architecture

```
  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
  │  URL Queue   │────▶│   Fetcher    │────▶│ Page Type    │────▶│   Parser     │
  │  + Priority  │     │  Playwright  │     │  Detector    │     │  Dispatch    │
  │  + Dedup     │     │  + Httpx     │     │  (8 signals) │     │  (per-site)  │
  └──────────────┘     └──────────────┘     └──────────────┘     └──────┬───────┘
                                                                        │
       ┌────────────────────────────────────────────────────────────────┘
       ▼
  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
  │  Entity      │────▶│  JSONL/CSV   │────▶│  Discover    │───▶ back to URL Queue
  │  Dedup       │     │  Writer      │     │  New Links   │
  └──────────────┘     └──────────────┘     └──────────────┘
```

### Core Infrastructure

| Module | Purpose |
|---|---|
| **`core/engine.py`** | `RunOrchestrator` — central pipeline coordinator with checkpoint/resume |
| **`core/queue/`** | Priority URL queue, canonical URL dedup, JSON-based checkpoint manager |
| **`core/fetcher/`** | Playwright browser fetcher (primary), httpx fallback, token-bucket rate limiter, exponential-backoff retry, circuit breaker |
| **`core/parser/`** | `BaseParser` ABC, `PageTypeDetector` (8 heuristics), parser dispatch |
| **`core/extractor/`** | HTML text cleaner, meta/JSON-LD extractors, entity normalizer |
| **`core/dedup/`** | Within-site entity dedup by name + aliases (doctor: name + hospital) |
| **`core/output/`** | Append-mode JSONL writer, CSV writer, HTML report generator |
| **`core/logging_/`** | loguru integration, thread-safe metrics collector |

## Target Sites

| Site | Domain | Entities |
|---|---|---|
| **好大夫** | `haodf.com` | Disease, Drug, Doctor, Treatment, Public QA |
| **春雨医生** | `chunyuyisheng.com` | Disease, Public QA |
| **微医** | `wedic.guahao.com` | Disease, Drug, Doctor |
| **健康160** | `disease.91160.com` | Disease, Symptom, Drug, Check |

## Quick Start

### Prerequisites

- Python 3.10+
- Chromium-compatible browser

### Installation

```bash
git clone https://github.com/KerwenX/medical-crawler.git
cd medical-crawler

pip install -r requirements.txt
playwright install chromium
```

### Usage

```bash
# Single-site crawl (50 pages)
python scripts/run_site.py --site haodf --max-urls 50

# Dry run — parse but don't save output
python scripts/run_site.py --site haodf --max-urls 20 --dry-run

# Full crawl (500 pages)
python scripts/run_site.py --site haodf --max-urls 500

# Resume interrupted run
python scripts/run_site.py --site haodf --resume

# Crawl all sites in parallel (default)
python scripts/run_all.py

# Crawl all sites sequentially (lighter on memory)
python scripts/run_all.py --sequential

# Re-crawl previously failed URLs
python scripts/retry_failed.py --site haodf

# Export aggregate statistics
python scripts/export_stats.py --output-dir outputs
```

### Output Structure

```
outputs/{run_id}/
│
├── jsonl/                   # Primary output — one file per entity type
│   ├── disease.jsonl
│   ├── symptom.jsonl
│   ├── drug.jsonl
│   ├── check.jsonl
│   ├── treatment.jsonl
│   ├── doctor.jsonl
│   ├── public_qa_knowledge.jsonl
│   └── relation.jsonl       # Inter-entity relation triples
│
├── csv/                     # Auxiliary review output (max 1000 rows)
│   ├── disease.csv
│   └── ...
│
├── reports/                 # Crawl reports
│   └── report_{timestamp}.html
│
└── checkpoints/             # Resumable checkpoint state
    └── checkpoint.json
```

### CLI Options

```
python scripts/run_site.py --help

  --site NAME          Target site (haodf|chunyu|weiyi|jiankang160)
  --max-urls N         Maximum URLs to process (default: from config)
  --dry-run            Parse but don't write output
  --resume             Resume from last checkpoint
  --checkpoint FILE    Path to checkpoint file
```

## Configuration

Two YAML files control the crawler:

- **`configs/sites.yaml`** — per-site settings: base URL, seed URLs, allowed domains, rate limits, concurrency, entity types, Playwright toggle
- **`configs/crawl.yaml`** — global defaults: output directory, checkpoint interval, headless mode, max retries

Example site config:

```yaml
haodf:
  name: haodf
  base_url: https://www.haodf.com
  seed_urls:
    - https://www.haodf.com/jibing/list.htm
  allowed_domains:
    - haodf.com
  rate_limit: 3.0          # requests per second
  max_concurrency: conservative  # or auto, or an integer like 8
  playwright: true
  entity_types:
    - disease
    - drug
    - doctor
    - treatment
    - public_qa_knowledge
```

### Concurrency Modes

`max_concurrency` supports three value types:

| Value | Behavior | Formula | Example (12 cores, 4 GB free) |
|---|---|---|---|
| `conservative` | Hardware-adaptive, safe for daily use | `min(1×CPU, 3×GB)` capped at 16 | **10** |
| `auto` | Hardware-adaptive, for dedicated crawl machines | `min(2×CPU, 5×GB)` capped at 32 | 20 |
| `N` (integer) | Fixed concurrency | As specified | 8 |

The hardware detector reads available memory at startup via OS APIs and computes the value once per crawl run.

## Testing

```bash
# All tests
pytest tests/ -v                  # 220 tests

# Core modules only
pytest tests/core/ -v

# Site parser tests (with HTML fixtures)
pytest tests/sites/ -v

# Specific module
pytest tests/core/test_engine.py -v
```

## Project Structure

```
medical_crawler/
├── schemas/              # Pydantic v2 models (7 entity types + relations)
├── core/
│   ├── engine.py         # RunOrchestrator — pipeline coordinator
│   ├── config/           # YAML config loader, SiteConfig, GlobalConfig, hardware detector
│   ├── scheduler/        # BaseSpider ABC, TaskScheduler
│   ├── queue/            # Priority URL queue, dedup, checkpoint/resume
│   ├── fetcher/          # Playwright + httpx, rate limiter, retry, circuit breaker
│   ├── parser/           # BaseParser ABC, PageTypeDetector (8 heuristics)
│   ├── extractor/        # Text cleaner, entity normalizer, field helpers
│   ├── dedup/            # Within-site entity dedup
│   ├── output/           # JSONL/CSV writers, report generation
│   └── logging_/         # loguru setup, metrics collector
├── sites/
│   ├── haodf/            # 好大夫 — spider + 5 parsers
│   ├── chunyu/           # 春雨医生 — spider + 2 parsers
│   ├── weiyi/            # 微医 — spider + 3 parsers
│   └── jiankang160/      # 健康160 — spider + 4 parsers
├── configs/
│   ├── sites.yaml        # Per-site configuration
│   └── crawl.yaml        # Global crawl defaults
├── scripts/              # CLI entry points (run_site, run_all, retry_failed, export_stats)
└── tests/
    ├── core/             # Unit tests for engine, queue, fetcher, parser, output
    └── sites/            # Parser tests with saved HTML fixtures
```

## License

MIT
