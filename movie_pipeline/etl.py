import os
import pandas as pd
import requests
import pymysql
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from time import time

# ================================================================
# 1. LOAD ENVIRONMENT VARIABLES
# ================================================================
load_dotenv()

MYSQL_DATABASE = os.getenv("MYSQL_DATABASE")
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_PORT = os.getenv("MYSQL_PORT")
OMDB_API_KEY = os.getenv("OMDB_API_KEY")

# ================================================================
# 2. DATABASE CONNECTION
# ================================================================
try:
    connection_str = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
    engine = create_engine(connection_str)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print(" Database connection successful!\n")
except Exception as e:
    print(" Database connection failed:", e)
    exit(1)

# ================================================================
# 3. EXTRACT DATA
# ================================================================
print("Extracting data...")

movies_path = os.path.join("data", "movies.csv")
ratings_path = os.path.join("data", "ratings.csv")

movies_df = pd.read_csv(movies_path)
ratings_df = pd.read_csv(ratings_path)

print(f" Loaded {len(movies_df)} movies and {len(ratings_df)} ratings.\n")

# ================================================================
# 4. CLEANING & TRANSFORMATION
# ================================================================
print("Cleaning movie data...")

def extract_year(title):
    import re
    match = re.search(r"\((\d{4})\)", title)
    return int(match.group(1)) if match else 0 

movies_df["release_year"] = movies_df["title"].apply(extract_year)
movies_df["release_year"] = movies_df["release_year"].fillna(0).astype(int)
movies_df["clean_title"] = movies_df["title"].str.replace(r"\(\d{4}\)", "", regex=True).str.strip()
movies_df["genres"] = movies_df["genres"].replace("(no genres listed)", None)

# ================================================================
# 5. ENRICH DATA VIA OMDb API WITH CACHE
# ================================================================
print("Enriching movies with OMDb API (using cache)...")

ENRICHED_CSV = "data/movies_enriched.csv"

if os.path.exists(ENRICHED_CSV):
    print("Found cached enriched data. Loading from CSV...")
    enriched_df = pd.read_csv(ENRICHED_CSV)
else:
    def fetch_omdb_data(title):
        try:
            url = f"http://www.omdbapi.com/?t={title}&apikey={OMDB_API_KEY}"
            response = requests.get(url, timeout=5)
            data = response.json()
            if data.get("Response") == "True":
                return {
                    "imdb_id": data.get("imdbID"),
                    "director": data.get("Director"),
                    "plot": data.get("Plot"),
                    "box_office": data.get("BoxOffice")
                }
        except Exception:
            pass
        return {"imdb_id": None, "director": None, "plot": None, "box_office": None}

    enriched_data = []
    total = len(movies_df)
    start_time = time()

    for i, (_, row) in enumerate(movies_df.iterrows(), 1):
        info = fetch_omdb_data(row["clean_title"])
        enriched_data.append(info)
        elapsed = time() - start_time
        remaining = elapsed / i * (total - i) if i > 0 else 0
        print(f"\r  Processed {i}/{total} | Estimated time left: {int(remaining)}s", end="")

    print("\n Movies enriched successfully!\n")
    enriched_df = pd.DataFrame(enriched_data)
    enriched_df.to_csv(ENRICHED_CSV, index=False)

movies_final = pd.concat([movies_df, enriched_df], axis=1)

# ================================================================
# 6. HANDLE NaN VALUES
# ================================================================
# For numeric columns -> 0
# For string/object columns -> None

for col in movies_final.columns:
    if movies_final[col].dtype in ['float64', 'int64']:
        movies_final[col] = movies_final[col].fillna(0)
    else:
        movies_final[col] = movies_final[col].where(pd.notnull(movies_final[col]), None)

ratings_df["timestamp"] = pd.to_datetime(ratings_df["timestamp"], unit="s")
ratings_df = ratings_df.where(pd.notnull(ratings_df), None)

# ================================================================
# 7. LOAD INTO DATABASE
# ================================================================
print("Loading data into MySQL...")

with engine.begin() as conn:
    # -------------------------------
    # Load genres safely
    # -------------------------------
    all_genres = set()
    for g in movies_final["genres"]:
        if g:
            all_genres.update(g.split("|"))
    genres_df = pd.DataFrame({"name": list(all_genres)})

    for _, row in genres_df.iterrows():
        conn.execute(text("INSERT IGNORE INTO genres (name) VALUES (:name)"), row.to_dict())

    genre_map = pd.read_sql("SELECT id, name FROM genres", conn).set_index("name")["id"].to_dict()

    # -------------------------------
    # Load movies
    # -------------------------------
    movies_to_load = movies_final[[
        "movieId", "clean_title", "release_year", "imdb_id", "director", "plot", "box_office"
    ]].rename(columns={"clean_title": "title"})

    for _, row in movies_to_load.iterrows():
        conn.execute(text("""
            INSERT INTO movies (movieId, title, release_year, imdb_id, director, plot, box_office)
            VALUES (:movieId, :title, :release_year, :imdb_id, :director, :plot, :box_office)
            ON DUPLICATE KEY UPDATE
                title=VALUES(title),
                release_year=VALUES(release_year),
                imdb_id=VALUES(imdb_id),
                director=VALUES(director),
                plot=VALUES(plot),
                box_office=VALUES(box_office),
                updated_at=CURRENT_TIMESTAMP;
        """), row.to_dict())

    # -------------------------------
    # Link movie_genres safely
    # -------------------------------
    movies_in_db = pd.read_sql("SELECT id, movieId FROM movies", conn)
    movie_id_map = movies_in_db.set_index("movieId")["id"].to_dict()

    movie_genre_links = []
    for _, row in movies_final.iterrows():
        mid = movie_id_map.get(row["movieId"])
        if row["genres"]:
            for g in row["genres"].split("|"):
                gid = genre_map.get(g)
                if mid and gid:
                    movie_genre_links.append((mid, gid))

    # Remove duplicates
    movie_genre_links = list(set(movie_genre_links))

    # Batch insert to avoid lock timeout
    BATCH_SIZE = 500
    for i in range(0, len(movie_genre_links), BATCH_SIZE):
        batch = movie_genre_links[i:i+BATCH_SIZE]
        conn.execute(
            text("INSERT IGNORE INTO movie_genres (movie_id, genre_id) VALUES (:movie_id, :genre_id)"),
            [{"movie_id": mid, "genre_id": gid} for mid, gid in batch]
        )

    # -------------------------------
    # Load ratings
    # -------------------------------
    ratings_df["movie_id"] = ratings_df["movieId"].map(movie_id_map)
    ratings_to_load = ratings_df.dropna(subset=["movie_id"])[["movie_id", "userId", "rating", "timestamp"]]

    for _, row in ratings_to_load.iterrows():
        conn.execute(text("""
            INSERT INTO ratings (movie_id, userId, rating, timestamp)
            VALUES (:movie_id, :userId, :rating, :timestamp)
        """), row.to_dict())

print("ETL pipeline completed successfully!")
