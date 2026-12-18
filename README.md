# Data Agent

Data Agent is a natural-language data assistant built with LangChain and LangGraph. It routes each user request to the appropriate workflow:

- **SQL analyst**: translates questions into PostgreSQL queries, checks the generated query for safety, executes approved read queries, and summarizes the result.
- **ETL analyst**: extracts data from an API or reads a local CSV, JSON, or Parquet file, then performs Pandas-based transformations and saves the result.

The repository includes sample ride-sharing data and a PostgreSQL loader so the SQL workflow can be run locally.

## How it works

```text
User question
     |
     v
Router (SQL or ETL)
   /             \
SQL analyst    ETL analyst
   |             |
PostgreSQL    Local files / API
```

The application uses Google Gemini models through `langchain-google-genai`. The default low-cost model selection is configured in `utils/llm_pick.py`.

## Requirements

- Python 3.13 or newer
- PostgreSQL (14+ recommended)
- A Google AI API key with access to the Gemini models configured in `utils/llm_pick.py`
- Internet access when using Gemini or API extraction

## Installation

Clone the repository and enter the project directory:

```bash
git clone <your-repository-url>
cd Data-Agent
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install the dependencies from the pinned requirements file:

```bash
pip install -r requirements.txt
```

The project metadata also declares the direct dependencies, including the Google Gemini integration. If your environment was installed only from `requirements.txt` and reports a missing `langchain_google_genai` module, install the project package as well:

```bash
pip install -e .
```

You can also use the project metadata with `uv`:

```bash
uv sync
```

## Environment configuration

Copy the example file and edit it:

```bash
copy .env.example .env        # Windows
# cp .env.example .env        # macOS/Linux
```

Add the following values to `.env`:

```dotenv
GOOGLE_API_KEY=your_google_ai_api_key

host=localhost
port=5432
database=postgres
user=postgres
password=your_postgres_password
```

`GOOGLE_API_KEY` is required because the application uses `ChatGoogleGenerativeAI`. The PostgreSQL variable names are lowercase because that is how the application reads them. Keep `.env` private; it is intentionally excluded from Git.

## PostgreSQL setup

1. Install and start PostgreSQL.
2. Create the database named in `.env` (the default is `postgres`), or change `database` to an existing database.
3. From the project root, load the included CSV files:

```bash
python feed_db.py
```

The loader creates the `public.users`, `public.vehicles`, `public.rides`, `public.payments`, and `public.ratings` tables, adds indexes and foreign keys, and imports the files in `data/`.

> **Important:** `feed_db.py` currently runs a `TRUNCATE ... CASCADE` before loading the CSV files. Do not run it against a database containing data you need to preserve.

## Run the assistant

Start the interactive command-line application:

```bash
python main.py
```

Enter a question when prompted. Examples:

```text
What are the ten most expensive completed rides?
Show the average rating by driver.
Read data/extract/extracted_data.csv and keep only rows for Bulbasaur.
```

The final answer is printed to the terminal. SQL questions require a working PostgreSQL connection; ETL questions can operate on local files and do not require PostgreSQL unless the requested operation uses the SQL workflow.

## ETL capabilities

The ETL tools support:

- Extracting JSON data from an HTTP API and saving it as CSV, JSON Lines, or Parquet.
- Reading CSV, JSON Lines, and Parquet files.
- Applying Pandas transformations generated from the natural-language request.
- Saving transformed data to a requested output path.

For API extraction, the current implementation expects the response JSON to contain a `results` array. A typical request can be phrased as:

```text
Extract data from https://example.com/api and save it as CSV in data/extract.
```

The repository already contains sample input and output folders:

```text
data/
├── users.csv
├── vehicles.csv
├── rides.csv
├── payments.csv
├── ratings.csv
├── extract/
└── transform/
```

## Project structure

```text
.
├── agents/
│   ├── data_agent.py       # Main router graph
│   ├── sql_analyst.py      # Natural-language to SQL workflow
│   └── etl_analyst.py      # ETL workflow
├── Models/schema.py        # Pydantic state and structured-output schemas
├── utils/
│   ├── database.py         # PostgreSQL schema inspection and query execution
│   ├── etl_tools.py        # File, API, and transformation tools
│   └── llm_pick.py         # Gemini model selection
├── data/                   # Sample CSV data and ETL folders
├── feed_db.py              # PostgreSQL schema creation and CSV loading
├── main.py                 # CLI entry point
├── pyproject.toml          # Project metadata and dependencies
└── requirements.txt        # Pinned environment dependencies
```

The `*_graph.png` files show the generated LangGraph workflows.

## Troubleshooting

### `KeyError: 'GOOGLE_API_KEY'` or authentication errors

Confirm that `.env` exists in the project root and contains a valid `GOOGLE_API_KEY`. Restart the terminal after changing environment variables if you are setting them outside `.env`.

### PostgreSQL connection errors

Check that PostgreSQL is running and that `host`, `port`, `database`, `user`, and `password` in `.env` match the local server. Run `python feed_db.py` before asking SQL questions.

### Missing or unsupported data file

Use a path to an existing `.csv`, `.json`, or `.parquet` file, or a folder containing one of those file types. Relative paths should be given from the project root.

### API extraction does not find records

The extractor currently normalizes `response.json()['results']`. APIs with a different response shape require a small change in `utils/etl_tools.py`.

## Security notes

- Never commit `.env` or API keys.
- Use a dedicated PostgreSQL user with only the permissions required by the application.
- Review generated SQL before using this project with sensitive or production data.
- The ETL workflow can execute generated Python/Pandas code. Run it only with trusted prompts, input files, and model providers.

## Development

There is currently no automated test suite in the repository. Before submitting changes, verify the relevant workflow manually:

```bash
python feed_db.py
python main.py
```

Keep generated data, credentials, and local environment files out of commits. Contributions that improve validation, test coverage, database safety, and configuration consistency are welcome.

## License

No license has been specified yet. Add a license file before distributing or accepting external contributions under defined terms.
