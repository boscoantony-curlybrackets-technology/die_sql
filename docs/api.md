# API

The API is read-only and exposes derived objects from:
- `norm.*` (dimensions and facts)
- `bi.*` (views)

## Endpoints
- `GET /health`
- `GET /meta/tables`
- `GET /dimensions/{name}?limit=&offset=`
- `GET /facts/{name}?limit=&offset=&from=&to=`
- `GET /views/{name}?limit=&offset=&from=&to=`
- `GET /views/{name}/schema`

## Filtering
`from` and `to` are applied if the target object includes one of:
- `activity_timestamp`
- `order_timestamp`
- `opened_at`

If none exist, the endpoint returns unfiltered rows.
