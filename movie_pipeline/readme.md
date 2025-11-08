# Movie ETL Pipeline

## Overview
This project is an ETL (Extract, Transform, Load) pipeline for movie and rating data. The pipeline performs the following tasks:

1. Extracts movie and rating data from CSV files (`movies.csv` and `ratings.csv`).
2. Cleans and transforms the data:
   - Extracts release year from movie titles.
   - Cleans movie titles and genres.
3. Enriches movie data using the OMDb API, fetching additional details like IMDb ID, director, plot, and box office. A cache is maintained to avoid repeated API calls.
4. Loads the cleaned and enriched data into a MySQL database, including:
   - `movies`
   - `ratings`
   - `genres`
   - `movie_genres` (linking movies to genres)

The pipeline is written in Python using `pandas`, `SQLAlchemy`, and `pymysql`.

---

## Folder Structure

```text
movie_pipeline/
├── .env
├── data
│   ├── movies.csv
│   └── ratings.csv
├── etl.py
├── schema.sql
├── requirements.txt
└── queries.sql
```

---

## Setup Instructions

1. **Clone the repository**:

```bash
git clone <your-repo-url>
cd movie_pipeline
```

2. **Create a virtual environment**:

```bash
python -m venv venv
# Activate environment
source venv/bin/activate   # Linux / macOS
venv\Scripts\activate      # Windows
```

3. **Install dependencies**:

```bash
pip install -r requirements.txt
```

4. **Configure environment variables**:

Create `.env` with the following:

```text
MYSQL_DATABASE=<your_db_name>
MYSQL_USER=<your_db_user>
MYSQL_PASSWORD=<your_db_password>
MYSQL_HOST=<your_db_host>
MYSQL_PORT=<your_db_port>
OMDB_API_KEY=<your_omdb_api_key>
```

5. **Create the MySQL database schema**:

```bash
mysql -u <user> -p < <path-to>/schema.sql
```

6. **Run the ETL pipeline**:

```bash
python etl.py
```

7. **Run SQL queries**:

```bash
mysql -u <user> -p <your_db_name> < queries.sql
```

---

## Design Choices & Assumptions

1. **Caching OMDb API responses**: To reduce redundant API calls, enriched movie data is saved to `data/movies_enriched.csv`.

2. **Data Cleaning**:
   - Extracted release year from movie title using regex.
   - Cleaned movie titles to remove year from the title.
   - Converted `(no genres listed)` to `None`.

3. **Database Insertion**:
   - Used `INSERT IGNORE` for genres to avoid duplicates.
   - Used `ON DUPLICATE KEY UPDATE` for movies to handle updates safely.

4. **Genres Handling**:
   - Movies can have multiple genres separated by `|`.
   - `movie_genres` table links movies and genres many-to-many.

---

## Challenges & Solutions

1. **OMDb API rate limits**:
   - Solved by caching results locally in `movies_enriched.csv`.

2. **Data inconsistencies**:
   - Some movies were missing release years or genres; handled with default values (`0` or `None`).

3. **Batch inserts for movie_genres**:
   - Large datasets caused lock timeouts; solved by inserting in batches of 500 rows.

4. **Data type issues**:
   - Converted timestamps and handled `NaN` values to ensure MySQL compatibility.

---

## Dependencies

```bash
Python 3.x
pandas
requests
SQLAlchemy
pymysql
python-dotenv
```

---

## Conclusion

This ETL pipeline provides a structured way to clean, enrich, and load movie and rating data into MySQL. It is scalable, handles API caching, batch inserts, and ensures data integrity. You can extend it further to include more enrichment sources, analytics, or visualization.
