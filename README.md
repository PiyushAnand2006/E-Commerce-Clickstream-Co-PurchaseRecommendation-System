# E-Commerce Clickstream & Co-Purchase Recommendation System

A Data Mining and Data Warehousing (DMDW) mini project that turns anonymous e-commerce activity into an interactive analytics and recommendation demo. It joins product clicks with purchases by session, loads a star schema, and uses Apriori to suggest products frequently bought together.

**Submission materials:** [Project report](reports/project_report.docx) · [Presentation](reports/presentation.pptx) · [Evaluation data](outputs/evaluation_metrics.csv)

![Streamlit Overview showing 75,000 sampled sessions, click and purchase counts, and session engagement](reports/screenshots/overview.png)

## What the project demonstrates

| Area | What you can inspect |
| --- | --- |
| ETL | Chunked clickstream ingestion, linked session sampling, timestamp normalization, duplicate handling, purchase-line validation, and basket construction |
| Data warehouse | Separate raw staging, session/product/time/event dimensions, and fact tables with defined row granularity |
| OLAP | Roll up revenue by month or year, drill down to daily totals, slice by event type, and dice purchases by item, category, and month |
| Market basket analysis | Frequent itemsets and association rules with support, confidence, and lift |
| Recommendations | Select an anonymized item ID, rank matching rules, and see explicitly labeled popularity suggestions when there are too few rule matches |
| Evaluation | Compare pure Apriori with a popularity baseline on the same held-out purchase sessions |

## Architecture

```mermaid
flowchart LR
    A[Yoochoose clicks and purchases] --> B[Chunked ingestion and session sampling]
    B --> C[Raw staging tables]
    B --> D[Cleaned events and purchase lines]
    D --> E[Star schema]
    D --> F[Session purchase baskets]
    F --> G[Apriori and held-out evaluation]
    G --> H[Rules and recommendation exports]
    E --> I[SQL OLAP queries]
    I --> J[Streamlit dashboard]
    H --> J
```

The warehouse follows these row definitions:

| Table | One row represents |
| --- | --- |
| `raw_clicks`, `raw_buys` | A sampled source record before cleaning |
| `dim_session` | An anonymous browsing session and its activity summary |
| `dim_product` | An anonymized Yoochoose item with its available category code |
| `dim_time` | A calendar date with day, month, quarter, and year attributes |
| `dim_event` | A supported event type |
| `fact_clickstream` | One cleaned product click |
| `fact_transaction` | One purchase line with price, quantity, and total amount |
| `association_rules` | One directed association rule and its metrics |

SQLite is the default for a local demo. The MySQL path loads the same data through [the supplied DDL](database/create_tables.sql), preserving the foreign keys and indexes. [Standalone OLAP queries](database/olap_queries.sql) can be run in MySQL Workbench.

## Run the project

### 1. Prepare the dataset

Download the click and purchase archives from the [Yoochoose dataset record](https://zenodo.org/records/7412233). Extract the files into the repository so the paths are:

```text
data/raw/yoochoose-clicks.dat
data/raw/yoochoose-buys.dat
```

The click file contains session ID, timestamp, item ID, and category. The purchase file contains session ID, timestamp, item ID, price, and quantity. The course demo uses both files. Raw data, cleaned CSVs, and the local SQLite database are kept outside Git.

Dataset credit: [YOOCHOOSE GmbH, ACM RecSys Challenge 2015](https://recsys.acm.org/recsys15/challenge/). See the [original dataset documentation and license](https://github.com/SabreLabs/RecSys/blob/master/data/dataset-README.md).

### 2. Install dependencies and build the demo

Run from the repository root. The submission was verified with Python 3.14.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m src.pipeline
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m streamlit run dashboard/app.py
```

On macOS or Linux, use `.venv/bin/python` in place of `.venv/Scripts/python.exe`. Open the local URL shown by Streamlit, usually `http://localhost:8501`. The first run scans the full click file in chunks to retain activity for the selected sessions. It writes the cleaned data to `data/processed/`, the SQLite database to `data/ecommerce_dw.db`, and model outputs to `outputs/`. Run the pipeline before the tests or dashboard on a fresh checkout.

### 3. Run against MySQL (optional)

1. Run [`database/create_database.sql`](database/create_database.sql) on a MySQL server.
2. In the terminal used for the pipeline and dashboard, set the connection URL for a user with access to the dedicated `ecommerce_dw` database:

   ```powershell
   $env:ECOMMERCE_MYSQL_URL = 'mysql+pymysql://USER:PASSWORD@127.0.0.1:3306/ecommerce_dw'
   ```

3. Run the pipeline and launch Streamlit using the commands above. The pipeline creates the warehouse tables and refreshes their contents in a transaction. Use a database dedicated to this project because a pipeline run replaces its warehouse data.

MySQL 8.4.9 was verified with all nine populated tables, seven foreign keys, and OLAP results matching the SQLite demo.

## Results on the submission sample

| Measure | Recorded result |
| --- | ---: |
| Sampled sessions | 75,000 |
| Cleaned product clicks | 466,467 |
| Cleaned purchase lines | 78,333 |
| Distinct products | 17,007 |
| Purchase baskets | 24,831 |
| Frequent itemsets | 568 |
| Association rules | 576 |

Each purchase session becomes a basket of distinct items. Apriori searches for item combinations that occur often enough to produce useful rules. **Support** is the share of mining baskets containing both sides of a rule. **Confidence** is the share of baskets with the antecedent that also contain the consequent. **Lift** compares confidence with the consequent's overall frequency. The dashboard ranks recommendations by confidence, lift, and support.

### Held-out evaluation

A seeded 80/20 split separates multi-item sessions before selecting the training product vocabulary or mining evaluation rules. The first item in each held-out basket is the query, and its other items are the targets. Both models are scored on the same 4,966 baskets. The Apriori evaluation uses rules alone, while the interactive dashboard can fill remaining slots with labeled popularity suggestions.

| Model | Precision@5 | Recall@5 | Hit rate@5 |
| --- | ---: | ---: | ---: |
| Apriori association rules | **5.88%** | **18.10%** | **23.56%** |
| Popularity baseline | 1.64% | 5.61% | 7.39% |

Apriori recovered a larger share of the held-out items on this sample. Precision@5 measures how many of the five recommendation slots matched a target, Recall@5 measures how many target items were recovered, and hit rate counts baskets with at least one match. [Run summary](outputs/pipeline_summary.json) · [Metrics CSV](outputs/evaluation_metrics.csv)

## Dashboard and viva walkthrough

| Page | What to show |
| --- | --- |
| Overview | Session counts, click and purchase mix, and activity over time |
| Customer Analytics | Engagement and hourly traffic by anonymous session |
| Product Analytics | Most viewed and purchased item IDs |
| Purchase Analytics | Daily sales, basket sizes, and purchase trends |
| Association Rules | Frequent combinations, rule metrics, and baseline comparison |
| Recommendations | Suggestions for a selected item ID, with rule and fallback labels |
| OLAP Analysis | Star schema, cleaning audit, and interactive warehouse queries |

For a short viva, start with **Overview**, then choose an item in **Recommendations** and explain one rule and one fallback. In **OLAP Analysis**, select **Dice (Product and Month)**, set the month to April, and choose item `214839995`. The submission sample returns **166 units**. Close on **Association Rules** by explaining how the held-out comparison was calculated.

[Recommendation screenshot](reports/screenshots/recommendations.png) · [OLAP screenshot](reports/screenshots/olap.png)

## Repository guide

| Path | Contents |
| --- | --- |
| [`src/`](src/) | Data loading, preprocessing, warehouse, mining, recommendations, and report generation |
| [`database/`](database/) | MySQL database creation, star schema, and OLAP queries |
| [`dashboard/`](dashboard/) | Streamlit entry point and seven dashboard pages |
| [`notebooks/`](notebooks/) | Exploratory data analysis, preprocessing, and Apriori notebooks |
| [`outputs/`](outputs/) | Frequent itemsets, association rules, recommendations, metrics, and run summary |
| [`reports/`](reports/) | Word report, PowerPoint presentation, charts, and live screenshots |
| [`tests/`](tests/) | Verification for the pipeline, warehouse, recommendations, and dashboard filtering |

Regenerate the report and presentation after a pipeline run with `.venv/Scripts/python.exe -m src.generate_reports`. The generator embeds the saved dashboard screenshots.

## Scope and limitations

- Yoochoose identifies sessions and item IDs. It does not provide persistent customer identities, product descriptions, or add-to-cart events.
- The sampler prioritizes sessions with multi-item purchases. Conversion, sales, and recommendation metrics describe that sample and should not be generalized to the full retailer.
- The recommendation engine models co-purchases within sessions. The evaluation does not measure future-session prediction or production performance.
