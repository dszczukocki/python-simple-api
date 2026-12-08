# Bookstore API

Five IT books with reviews and ratings. Data is kept in memory and is lost on restart.

## Setup

Copy `.env.example` to `.env` and set the admin credentials. The app does not start without them.

```bash
cp .env.example .env
uv run --env-file .env python-simple-api 
```

## Endpoints
Access via /docs endpoint or requests.http.
Admin endpoints require user/pass (.env for app / http-client.private.env.json for requests.http)
