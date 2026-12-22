import json
import logging
import os
import time
from contextlib import asynccontextmanager

import psycopg
import redis
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel
from redis.backoff import NoBackoff
from redis.retry import Retry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("api")

DB_HOST = os.environ.get("DB_HOST", "postgres")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
CACHE_KEY = "item:all"
CACHE_TTL = 30  # secs
REQUESTS = Counter(
    "http_requests_total", "total HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP requests latency in seconds",
    ["method", "path"],
)
CACHE = Counter("items_cache_total", "Cache lookups for /items", ["result"])

cache = redis.Redis(
    host=REDIS_HOST,
    port=6379,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
    retry=Retry(NoBackoff(), 0),
    decode_responses=True,
)


def db_conn():
    return psycopg.connect(
        host=DB_HOST,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    with db_conn() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS items ("
            "id SERIAL PRIMARY KEY, name TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now())"
        )
    log.info("items table ready")
    yield


app = FastAPI(title="homelab-api", lifespan=lifespan)


@app.middleware("http")
async def metric_middleware(request: Request, call_next):
    """Records count and latency of every request, labelled by route template."""
    if request.url.path == "/metrics":
        return await call_next(request)
    start = time.perf_counter()
    status = 500  # if the handler raises, the request counts as a server error
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(request.method, path).observe(time.perf_counter() - start)


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class ItemIn(BaseModel):
    name: str


@app.get("/livez")
def livez():
    """The process is alive. Does not check dependencies."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Can this pod serve traffic? Only citrical dependencies (Postgres)."""
    try:
        with db_conn() as conn:
            conn.execute("SELECT 1")
    except Exception as e:
        log.error("not ready,postgres not responding: %s", e)
        raise HTTPException(status_code=503, detail={"postgres": "error"})
    return {"status": "ready"}


@app.get("/health")
def health():
    """Dependencies status. Postgres is critical; Redis is not."""
    status = {}
    try:
        with db_conn() as conn:
            conn.execute("SELECT 1")
            status["postgres"] = "ok"
    except Exception as e:
        log.error("postgres not responding: %s", e)
        status["postgres"] = "error"
    try:
        cache.ping()
        status["redis"] = "ok"
    except redis.RedisError as e:
        log.warning("redis not responding: %s", e)
        status["redis"] = "error"
    if status["postgres"] == "error":
        raise HTTPException(status_code=503, detail=status)
    return status


@app.get("/items")
def list_items():
    try:
        cached = cache.get(CACHE_KEY)
        if isinstance(cached, str):
            CACHE.labels("hit").inc()
            return {"source": "cache", "items": json.loads(cached)}
        CACHE.labels("miss").inc()
    except redis.RedisError as e:
        CACHE.labels("error").inc()
        log.warning("redis unavailable, falling back to postgres: %s", e)

    with db_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, created_at FROM items ORDER BY id"
        ).fetchall()
    items = [{"id": r[0], "name": r[1], "created_at": r[2].isoformat()} for r in rows]

    try:
        cache.setex(CACHE_KEY, CACHE_TTL, json.dumps(items))
    except redis.RedisError:
        pass
    return {"source": "postgres", "items": items}


@app.post("/items", status_code=201)
def create_item(item: ItemIn):
    with db_conn() as conn:
        row = conn.execute(
            "INSERT INTO items (name) VALUES (%s) RETURNING id", (item.name,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=500, detail="insert returned no id")
    try:
        cache.delete(CACHE_KEY)
    except redis.RedisError as e:
        log.warning("could not invalidate cache: %s", e)
    log.info("item created id=%s", row[0])
    return {"id": row[0], "name": item.name}
