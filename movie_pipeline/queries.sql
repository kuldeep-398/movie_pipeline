-- SOURCE E:/PentagonSpace Projects/movie/movie_pipeline/queries.sql;

-- Query 1: Highest-rated movie 
SELECT 
    m.title,
    AVG(r.rating) AS avg_rating,
    COUNT(r.id) AS rating_count
FROM movies m
JOIN ratings r ON m.movieId = r.movie_id
GROUP BY m.movieId
ORDER BY avg_rating DESC
LIMIT 1;



-- Query 2: Top 5 movie genres that have the highest average rating
SELECT 
    g.name AS genre,
    AVG(r.rating) AS avg_rating,
    COUNT(r.id) AS rating_count
FROM movies m
JOIN ratings r ON m.movieId = r.movie_id
JOIN movie_genres mg ON m.movieId = mg.movie_id
JOIN genres g ON mg.genre_id = g.id
GROUP BY g.id
ORDER BY avg_rating DESC
LIMIT 5;




-- Query 3: Director with the most movies 
SELECT 
    director,
    COUNT(*) AS movie_count
FROM movies
WHERE director IS NOT NULL AND director != '0' AND director != 'N/A'
GROUP BY director
ORDER BY movie_count DESC
LIMIT 1;



-- Query 4: Average rating of movies released each year

SELECT 
    m.release_year,
    AVG(r.rating) AS avg_rating,
    COUNT(r.id) AS num_ratings
FROM movies m
JOIN ratings r ON m.movieId = r.movie_id
GROUP BY m.release_year
ORDER BY m.release_year;
