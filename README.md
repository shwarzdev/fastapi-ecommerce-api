# fastapi-ecommerce-api

Built this as a backend for a small shop project. FastAPI + Postgres, nothing fancy. JWT auth, products, orders. Run it with docker-compose.

## Stack

- FastAPI
- PostgreSQL (SQLAlchemy ORM)
- JWT (access + refresh tokens via python-jose)
- Pydantic v2
- Docker Compose for local dev

## Running it

Copy the env file and fill in your values:

```bash
cp .env.example .env
```

Then spin up with docker:

```bash
docker-compose up --build
```

API will be at `http://localhost:8000`. Docs at `/docs`.

If you want to run without docker, make sure you have a Postgres instance running and set `DATABASE_URL` in your `.env`, then:

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Tables get created automatically on startup (SQLAlchemy `create_all`). Not using Alembic migrations yet — that's on the list for when the schema stabilizes.

## Endpoints

**Auth**
- `POST /auth/register` — create account
- `POST /auth/login` — get access + refresh token
- `POST /auth/refresh` — swap refresh token for new pair
- `POST /auth/logout` — revoke refresh token

**Products**
- `GET /products` — list products, supports `search`, `category_id`, `min_price`, `max_price`, `in_stock`, pagination
- `GET /products/{id}` — single product
- `POST /products` — create (admin)
- `PATCH /products/{id}` — update (admin)
- `DELETE /products/{id}` — soft delete (admin)
- `GET /products/categories/all` — list categories
- `POST /products/categories` — create category (admin)

**Orders**
- `POST /orders` — place an order
- `GET /orders` — list orders (own orders; admins see all)
- `GET /orders/{id}` — order detail
- `POST /orders/{id}/cancel` — cancel pending/confirmed order
- `PATCH /orders/{id}/status` — update status (admin)

**Users**
- `GET /users/me` — own profile
- `PATCH /users/me` — update email/username
- `POST /users/me/change-password`
- `GET /users` — list all users (admin)
- `DELETE /users/{id}` — deactivate user (admin)

## Auth flow

Login returns both an access token (30min) and a refresh token (7 days). Send the access token as `Authorization: Bearer <token>`. When it expires, hit `/auth/refresh` with the refresh token to get a new pair. Old refresh token gets revoked on use.

## Notes

- Stock is decremented on order creation, restored on cancel
- Products are soft-deleted (just sets `is_active = false`)
- Admin flag on the user model — set it directly in the DB for now, no admin creation endpoint
- CORS is wide open (`*`) — lock it down if you deploy this anywhere real

## TODO

- Alembic migrations
- Proper admin creation flow
- Email notifications (order confirmations etc)
- Images on products (S3 or similar)
- Rate limiting
- Tests — there are none, sorry
