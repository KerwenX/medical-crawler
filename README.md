# Medical Crawler Framework

<h4 align="center">通用 Crawl Framework + 站点插件 &mdash; 中文医疗数据爬虫</h4>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/tests-220%20passed-green" alt="220 tests passed">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT License">
  <img src="https://img.shields.io/badge/sites-4-orange" alt="4 target sites">
</p>

<p align="center">
A modular, async-first crawler framework that extracts structured medical entities from Chinese healthcare websites. Built around a &quot;<strong>universal pipeline + site plugins</strong>&quot; architecture with Playwright, checkpoint/resume, rate limiting, circuit breaking, and multi-format output.
</p>

---

## Features

- **Plug-and-Play Sites** &mdash; Add a new target site by implementing a spider + parsers; the framework handles the rest.
- **Async Concurrency** &mdash; Semaphore-controlled parallel fetching per site, managed by an async main loop.
- **8-Signal Page Type Detection** &mdash; URL pattern, title, h1/h2, breadcrumb, JSON-LD, meta, DOM structure, and site-specific rules.
- **Resilience** &mdash; Token bucket rate limiter, exponential backoff retry, circuit breaker, and interval-based checkpointing.
- **Multi-Entity Extraction** &mdash; Disease, Symptom, Drug, Check, Treatment, Doctor, Public QA, and Relations.
- **Streaming Writes** &mdash; Append-mode JSONL output; entities are written immediately after parsing, no buffering.
- **Entity Dedup** &mdash; Per-site dedup by `standard_name + aliases` (or `name + hospital` for doctors).
- **Checkpoint / Resume** &mdash; Queue snapshot + run state saved periodically; resume from where you left off.

---

## Architecture

```
                           +------------------+
                           |  configs/*.yaml   |
                           +--------+---------+
                                    |
                                    v
+----------+    +----------+    +----------+    +----------+    +----------+
| URL      |    | Fetcher  |    | Page     |    |  Site    |    |  Output  |
| Queue    +--->| (async)  +--->| Type     +--->| Parser   +--->| JSONL/CSV|
| + Dedup  |    | + Retry  |    | Detector |    | Dispatch |    | + Report |
+----------+    | + RL     |    +----------+    +----------+    +----------+
                | + CB     |
                +----------+
                       |
                       v
                +----------+
                | Discover |
                | Links    |
                +----------+
                       |
           +-----------+-----------+
           |                       |
           v                       v
   +----------+            +----------+
   | URL Dedup|            | Priority |
   | Check    |            | Enqueue  |
   +----------+            +----------+
```

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 2. Crawl a single site (dry-run first)
python scripts/run_site.py --site haodf --max-urls 20 --dry-run

# 3. Full crawl
python scripts/run_site.py --site haodf --max-urls 500

# 4. Crawl all sites
python scripts/run_all.py

# 5. Resume from checkpoint
python scripts/run_site.py --site haodf --resume

# 6. Export stats
python scripts/export_stats.py --output-dir outputs/{run_id}
```

## CLI Reference

| Command | Description |
|---|---|
| `python scripts/run_site.py --site <name>` | Crawl a single site |
| `python scripts/run_site.py --site <name> --max-urls 500` | Crawl with URL limit |
| `python scripts/run_site.py --site <name> --dry-run` | Parse only, no file writes |
| `python scripts/run_site.py --site <name> --resume` | Resume from last checkpoint |
| `python scripts/run_site.py --site <name> --headed` | Show browser window |
| `python scripts/run_all.py` | Crawl all configured sites |
| `python scripts/retry_failed.py` | Re-crawl failed URLs |
| `python scripts/export_stats.py` | Export aggregate statistics |

Or via installed console scripts:

```bash
medical-crawl --site haodf --max-urls 500
medical-crawl-all
medical-crawl-retry
medical-crawl-stats
```

## Target Sites

| Site | Domain | Entity Types | Parsers |
|---|---|---|---|
| 好大夫在线 | `haodf.com` | disease, drug, doctor, public_qa_knowledge | 4 |
| 春雨医生 | `chunyuyisheng.com` | disease, public_qa_knowledge | 2 |
| 微医 | `wedic.guahao.com` | disease, drug, doctor | 3 |
| 健康160 | `disease.91160.com` | disease, symptom, drug, check | 4 |

## Entity Schema

7 core entity types, each defined as a Pydantic v2 model with full provenance tracking.

| Entity | ID Prefix | Key Fields |
|---|---|---|
| **Disease** | `dis_` | standard_name, aliases, summary, causes[], symptoms[], checks[], treatments[], medications[], departments[], prevention[], complications[], related_diseases[], risk_groups[] |
| **Symptom** | `sym_` | standard_name, description, possible_diseases[], departments[], related_symptoms[], checks[] |
| **Drug** | `drg_` | standard_name, generic_name, brand_names[], indications[], dosage, contraindications[], adverse_reactions[], precautions[], interactions[] |
| **Check** | `chk_` | standard_name, purpose, applicable_diseases[], applicable_symptoms[], preparation, procedure, result_interpretation |
| **Treatment** | `trt_` | standard_name, description, applicable_diseases[], method, precautions[] |
| **Doctor** | `doc_` | name, hospital, department, title, specialties[], public_profile |
| **Public QA** | `qa_` | question_title, desensitized_question, related_diseases[], medical_advice[], medication_advice[], risk_warnings[] |

**Relation** is an independent entity type &mdash; `(subject, predicate, object)` triples with 20 defined predicates (`disease_has_symptom`, `disease_has_check`, `disease_belongs_to_department`, etc.) written to `relation.jsonl`.

Every entity carries `source_site` + `source_url` + `field_provenance` for full traceability.

## Design Principles

> Defined by [CONTEXT.md](CONTEXT.md).

1. **Authentic** &mdash; Raw page data preserved as-is. No terminology normalization, synonym merging, or content rewriting.
2. **Effective** &mdash; No privacy redaction. No data loss from source pages.
3. **Authoritative** &mdash; Every record traceable to exact source URL. No inference or gap-filling.
4. **Collect-Only** &mdash; The crawler is a data collection tool. It makes no semantic modifications to medical content.

## Output Structure

```
outputs/{run_id}/
├── jsonl/                      # Primary output
│   ├── disease.jsonl
│   ├── symptom.jsonl
│   ├── drug.jsonl
│   ├── check.jsonl
│   ├── treatment.jsonl
│   ├── doctor.jsonl
│   ├── public_qa_knowledge.jsonl
│   └── relation.jsonl          # Entity relationship triples
├── csv/                        # Review samples (max 1000 rows each)
│   ├── disease.csv
│   └── ...
├── logs/
│   ├── run.log
│   └── errors.log
├── reports/
│   ├── crawling_report.json
│   ├── parse_report.json
│   └── coverage_report.json
├── state/
│   ├── queue_snapshot.jsonl    # For checkpoint/resume
│   └── run_state.json
└── failed_urls.jsonl
```

## Configuration

### Per-Site ([configs/sites.yaml](configs/sites.yaml))

```yaml
- name: haodf
  base_url: "https://www.haodf.com"
  seed_urls:
    - "https://www.haodf.com/citiao/jibing-list.htm"
  allowed_domains: ["haodf.com"]
  rate_limit: 0.5          # seconds between requests
  max_concurrency: 2       # parallel fetches
  bfs:
    max_depth: 2
    max_urls_per_seed: 2000
  entity_types:
    - disease
    - drug
    - doctor
    - public_qa_knowledge
  playwright: true
```

### Global ([configs/crawl.yaml](configs/crawl.yaml))

```yaml
output_root: "outputs"
checkpoint_interval_seconds: 30
checkpoint_interval_urls: 50
browser_type: "chromium"
headless: true
default_rate_limit: 1.0            # seconds
default_max_concurrency: 4
default_request_timeout_ms: 30000
```

## RunStatStatus Summary

During a crawl, status is logged at configurable intervals:

```
[haodf] discovered=1294 fetched=487 parsed=421 failed=3 skipped=63 rate=2.3/s elapsed=212s
```

## Adding a New Site

1. Create `sites/<name>/spider.py` with a `BaseSpider` subclass implementing `discover_seeds()`, `discover_links()`, `get_parsers()`.
2. Create per-entity parsers in `sites/<name>/parsers/`, each extending `BaseParser`.
3. Add a site entry to `configs/sites.yaml` with seeds, domains, rate limits, and entity types.
4. Register the spider in `scripts/run_site.py`'s `SITE_SPIDERS` dict.
5. Run: `python scripts/run_site.py --site <name> --dry-run`.

## Testing

```bash
# All tests
pytest tests/ -v

# Core modules only
pytest tests/core/ -v

# Site parser tests (with HTML fixtures)
pytest tests/sites/ -v

# Specific test file
pytest tests/core/test_engine.py -v
```

## Project Structure

```
medical_crawler/
├── schemas/                  Pydantic v2 entity models (7 types + relations)
├── core/
│   ├── engine.py             RunOrchestrator — central pipeline coordinator
│   ├── config/               YAML loader, SiteConfig, GlobalConfig
│   ├── scheduler/            BaseSpider ABC
│   ├── queue/                URL queue (priority heap), dedup, checkpoint
│   ├── fetcher/              Playwright + httpx, rate limiter, retry, circuit breaker
│   ├── parser/               BaseParser ABC, PageTypeDetector, ParserDispatch
│   ├── extractor/            Text cleaner, entity normalizer, field helpers (JSON-LD, meta, table)
│   ├── dedup/                EntityDedup — per-type name+alias (doctor: name+hospital)
│   ├── output/               JSONL writer (append), CSV writer, report generator
│   └── logging_/             loguru setup, thread-safe MetricsCollector
├── sites/
│   ├── haodf/                Spider + disease/drug/doctor/QA parsers
│   ├── chunyu/               Spider + disease/QA parsers
│   ├── weiyi/                Spider + disease/drug/doctor parsers
│   └── jiankang160/           Spider + disease/symptom/drug/check parsers
├── configs/
│   ├── sites.yaml            Per-site config (seeds, rate limits, URL patterns)
│   └── crawl.yaml            Global defaults
├── scripts/                   CLI entry points (run_site, run_all, retry, stats)
└── tests/
    ├── core/                  Unit tests for all core modules
    └── sites/                 Parser tests with saved HTML fixtures
```

## License

MIT
