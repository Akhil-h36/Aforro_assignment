# Aforro Backend Assignment

A Django REST Framework backend for a multi-store inventory and ordering system, with product search, autocomplete, Redis caching, rate limiting, and async order-confirmation via Celery.

## Tech Stack

- Django 5 + Django REST Framework
- PostgreSQL
- Redis (caching + rate limiting + Celery broker/result backend)
- Celery (async tasks)
- drf-spectacular (OpenAPI/Swagger docs)
- Docker & Docker Compose

## Project Structure

```
apps/
  products/   # Category, Product models + signals for cache invalidation
  stores/     # Store, Inventory models + inventory listing API + signals
  orders/     # Order, OrderItem models + order creation/listing API + Celery task
  search/     # Product search + autocomplete APIs, caching logic
config/       # settings, urls, celery app
tests/        # test suite (order logic, inventory, search, autocomplete)
```

## Setup — Local Development

1. Create and activate a virtual environment:
   ```powershell
   python -m venv myenv
   myenv\Scripts\Activate.ps1
   ```

2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

3. Create a Postgres database and user:
   ```sql
   CREATE DATABASE aforro_db;
   CREATE USER aforro_user WITH PASSWORD 'aforro_pass';
   GRANT ALL PRIVILEGES ON DATABASE aforro_db TO aforro_user;
   ALTER ROLE aforro_user CREATEDB;  -- needed to run tests
   \c aforro_db
   GRANT ALL ON SCHEMA public TO aforro_user;
   ALTER SCHEMA public OWNER TO aforro_user;
   ```

4. Start Redis (e.g. via Docker):
   ```powershell
   docker run -d --name aforro-redis -p 6379:6379 redis:7-alpine
   ```

5. Create a `.env` file in the repo root:
   ```
   DEBUG=True
   SECRET_KEY=dev-secret-key-change-me
   DB_NAME=aforro_db
   DB_USER=aforro_user
   DB_PASSWORD=aforro_pass
   DB_HOST=localhost
   DB_PORT=5432
   REDIS_URL=redis://localhost:6379/0
   CELERY_BROKER_URL=redis://localhost:6379/1
   CELERY_RESULT_BACKEND=redis://localhost:6379/2
   ```

6. Run migrations and seed data:
   ```powershell
   python manage.py migrate
   python manage.py seed_data
   python manage.py createsuperuser
   ```

7. Run the server:
   ```powershell
   python manage.py runserver
   ```

8. In a separate terminal, run the Celery worker:
   ```powershell
   celery -A config worker --loglevel=info --pool=solo
   ```
   (`--pool=solo` is a Windows-only workaround; omit it on Linux/Mac.)

## Setup — Docker

```powershell
docker compose up --build
```

Starts Postgres, Redis, the Django API, and the Celery worker together. Migrations run automatically on startup.

Then, in a separate terminal:
```powershell
docker compose exec web python manage.py seed_data
docker compose exec web python manage.py createsuperuser
```

The API is available at `http://localhost:8000/`.



### Sample: Create Order

Request:
```
POST /orders/
Content-Type: application/json

{
  "store_id": 1,
  "items": [{"product_id": 1, "quantity_requested": 2}]
}
```

Response (201):
```json
{
  "id": 5,
  "store_id": 1,
  "status": "CONFIRMED",
  "created_at": "2026-08-15T10:00:00Z",
  "items": [{"product_id": 1, "product_title": "Wireless Mouse", "quantity_requested": 2}]
}
```

### Sample: Order Listing

```


Response:
```json
{"suggestions": ["Wireless Mouse", "Wireless Keyboard"]}
```

## Caching & Async Logic

**Caching (search API):** Responses from `/api/search/products/` are cached in Redis for 5 minutes, keyed by the full query string plus a version number. Any change to a Product, Category, or Inventory row (via Django signals) increments that version, instantly invalidating all previously cached search results without needing to track/delete individual keys.

**Rate limiting (autocomplete API):** `/api/search/suggest/` is limited to 20 requests/minute per IP via `django-ratelimit`, backed by the same Redis cache. Exceeding the limit returns `429` with a JSON error body.

**Async task (Celery):** When an order is `CONFIRMED`, an order-confirmation task is enqueued via `transaction.on_commit()` inside the atomic order-creation transaction — guaranteeing the task only fires if the DB transaction actually commits. The task (`apps/orders/tasks.py`) logs the confirmation; in production this would call a real email/SMS provider.


## Assumptions & Technical Decisions

- "Total number of items" in order listing = sum of `quantity_requested` across all line items in the order, not the count of distinct products.
- `in_stock` filter: when `store_id` is given, checks that store's quantity; when omitted, checks if *any* store has stock for that product.
- Missing/unknown `product_id` in an order request is treated as a `400` validation error (malformed input); a valid product with no inventory row at the requested store is treated as 0 stock (a business condition contributing to rejection, not an error).
- Search "relevance" sort uses a lightweight scored ranking (exact title match > prefix match > contains match) rather than true full-text search — the assignment explicitly allows multi-field `icontains` logic; see Scalability below for the upgrade path.
- `Inventory` enforces at most one row per (store, product) via a database-level `UniqueConstraint`, not just application logic.
- Concurrent order placement is protected with `select_for_update()` row locking on Inventory during the atomic transaction, preventing overselling under race conditions.

## Scalability Considerations

- **Search:** upgrade from `icontains`/scored ranking to Postgres full-text search (`SearchVector`/`SearchRank`) or the `pg_trgm` extension for fuzzy/typo-tolerant matching; for very large catalogs, move to Elasticsearch/OpenSearch.
- **Read/write separation:** search and inventory-listing traffic is read-heavy; a read replica would offload this from the primary DB handling order writes.
- **Caching:** the version-bump cache invalidation strategy is O(1) regardless of catalog size; could be extended with cache warming for popular queries via a periodic Celery Beat task.
- **Pagination:** current pagination is offset-based (`PageNumberPagination`); cursor-based pagination would perform better at very large offsets.
- **Serving:** `manage.py runserver` is used here for simplicity; production would use Gunicorn/Uvicorn behind Nginx, with connection pooling (PgBouncer) for Postgres under high concurrency.
- **Celery:** currently a single worker with the default pool; horizontal scaling is just adding more worker containers/replicas pointed at the same Redis broker.

## Repository

GitHub: https://github.com/Akhil-h36/Aforro_assignment
