# NL Dashboard

Natural language → SQL → AI insights → Dashboard.

## Project structure

```
nl_dashboard/
├── core/
│   ├── __init__.py
│   ├── config.py        # env vars
│   ├── db.py            # LangChain SQLDatabase wrapper
│   ├── llm.py           # Gemini LLM factory
│   └── security.py      # SQL safety guard
├── engine/
│   ├── __init__.py
│   ├── sql_agent.py     # NL → SQL (schema-aware)
│   ├── insight_engine.py # SQL result → insights + viz spec
│   └── query_engine.py  # Orchestrates the full pipeline
├── api/
│   ├── __init__.py
│   └── routes.py        # FastAPI routes
├── frontend/
│   └── app.py           # Streamlit dashboard
├── main.py              # FastAPI app entry point
├── seed_db.py           # Creates sample SQLite DB for testing
├── requirements.txt
└── .env.example
```

## Quick start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env and set your GOOGLE_API_KEY
```

### 3. Create sample database (optional — skip if using your own DB)
```bash
python seed_db.py
```

### 4. Start the API
```bash
python main.py
# API runs at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
```

### 5. Start the frontend (separate terminal)
```bash
streamlit run frontend/app.py
# Opens at http://localhost:8501
```

## Using your own database

Edit `.env`:
```
DATABASE_URL=postgresql://user:password@localhost:5432/mydb
# or
DATABASE_URL=mysql+pymysql://user:password@localhost/mydb
# or
DATABASE_URL=sqlite:///./mydb.db
```

## Sample questions (with the seed DB)
- Show me total revenue by region
- What are the top 5 products by revenue?
- Show monthly revenue trend for 2024
- How many orders did each customer place?
- Which region has the most customers?

## API

`POST /query`
```json
{ "question": "Show me total revenue by region" }
```

Response includes:
- `sql` — the generated query
- `result` — raw data rows
- `insights` — AI summary, bullets, anomalies
- `dashboard.widgets` — ready-to-render widget specs