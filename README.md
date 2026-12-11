# E-Commerce Clickstream & Co-Purchase Recommendation System

An end-to-end **Data Mining & Data Warehousing (DMDW)** analytics application built on the **Yoochoose RecSys Challenge 2015** dataset. It integrates chunked ETL preprocessing, a Star Schema data warehouse (MySQL DDL + SQLAlchemy/SQLite local runtime), OLAP operations (Roll-up, Drill-down, Slice, Dice), Apriori association rule mining, co-purchase recommendation ranking with Precision@5 / Recall@5 evaluation, and a multi-page light-gradient **Streamlit** analytics dashboard.

## Project Structure

```text
E-commerce/
├── .streamlit/config.toml         # Light gradient theme & chart palette configuration
├── data/
│   ├── raw/                       # yoochoose-clicks.dat & yoochoose-buys.dat
│   ├── processed/                 # clean_clicks.csv, clean_buys.csv, transaction_baskets.csv
│   └── ecommerce_dw.db            # Local SQLite Star Schema warehouse (MySQL compatible)
├── database/
│   ├── create_database.sql        # MySQL database creation script
│   ├── create_tables.sql          # Star Schema DDL (dimensions, facts, association_rules)
│   └── olap_queries.sql           # Roll-up, Drill-down, Slice, and Dice analytical SQL
├── src/
│   ├── data_loader.py             # Chunked Yoochoose data loader & session sampler
│   ├── preprocessing.py           # Data cleaning, timestamp conversion, basket generation
│   ├── warehouse.py               # Star Schema builder, ETL loader, and OLAP query engine
│   ├── association_mining.py      # Apriori frequent itemsets, rules, Precision@5/Recall@5
│   ├── recommendation.py          # Co-purchase recommendation engine + popularity fallback
│   └── pipeline.py                # End-to-end pipeline orchestrator
├── dashboard/
│   ├── app.py                     # Multi-page Streamlit entrypoint (st.navigation)
│   ├── theme.py                   # Light-gradient UX styling, KPI cards, cached loaders
│   └── pages/
│       ├── overview.py            # Executive funnel, KPIs, trends & top products
│       ├── customer_analytics.py  # Session behavior, hourly clicks & engagement tiers
│       ├── product_analytics.py   # Top viewed/purchased items & catalog conversion
│       ├── purchase_analytics.py  # Daily revenue, cohort comparisons & basket sizes
│       ├── association_rules.py   # Support/Confidence/Lift explorer & model evaluation
│       ├── recommendations.py     # Interactive Frequently Bought Together engine
│       └── olap_analysis.py       # Star Schema ER diagram, audit & OLAP query runner
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_data_preprocessing.ipynb
│   └── 03_apriori_analysis.ipynb
├── outputs/                       # frequent_itemsets.csv, association_rules.csv, recommendations.csv
├── reports/                       # project_report.docx, presentation.pptx
├── tests/test_pipeline.py         # Automated verification suite (TC01-TC11)
└── requirements.txt
```

## Quick Start

1. **Activate virtual environment & install dependencies**
   ```powershell
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Run the full ETL, Warehouse, Apriori & Recommendation pipeline**
   ```powershell
   python -m src.pipeline
   ```
   *(Optional: set `ECOMMERCE_MYSQL_URL="mysql+pymysql://user:password@localhost:3306/ecommerce_dw"` to load directly into MySQL Server after running `database/create_database.sql` and `database/create_tables.sql`.)*

3. **Launch the Streamlit Analytics Dashboard**
   ```powershell
   streamlit run dashboard/app.py
   ```

4. **Run automated tests**
   ```powershell
   pytest -v
   ```
