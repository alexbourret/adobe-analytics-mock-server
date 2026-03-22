# Adobe Analytics v2.0 Mock Server (Python)

A lightweight mock server that imitates core Adobe Analytics 2.0 API endpoints.

## Features

- Bearer token auth check (`Bearer token-demo`)
- `GET /discovery/me`
- `GET /api/{globalCompanyId}/users/me`
- `GET /api/{globalCompanyId}/collections/suites`
- `GET /api/{reportId}/reportsuites/collections/suites`
- `GET /api/{globalCompanyId}/dimensions?rsid=...`
- `GET /api/{globalCompanyId}/metrics?rsid=...`
- `GET /api/{globalCompanyId}/segments`
- `GET /api/{globalCompanyId}/calculatedmetrics`
- `GET /api/{globalCompanyId}/reports`
- `POST /api/{globalCompanyId}/reports`
- `GET /api/{globalCompanyId}/reports/top-items`
- `GET|POST /admin/1.4/rest` (v1.4 compatibility)
- `GET|POST /ims/token/v3` (IMS token mock)

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python mock_adobe_analytics_server.py
```

Server runs at: `http://localhost:8000`
Swagger docs: `http://localhost:8000/docs`

## Mock Credentials

Use this header for all API calls:

```text
Authorization: Bearer token-demo
```

For v1.4 you can also pass query param:

```text
access_token=token-demo
```

IMS token endpoint always returns:

```text
access_token: token-demo
```

Supported `globalCompanyId`: `demo-global-co`
Supported report suites (RSIDs): `demo_rsid`, `shop_rsid`

Compatibility endpoint:
- `GET /api/{reportId}/reportsuites/collections/suites`
- `reportId` can be either `demo-global-co` or one of the RSIDs (`demo_rsid`, `shop_rsid`)

`/dimensions` and `/metrics` compatibility:
- Path segment can be either a `globalCompanyId` or an RSID
- Accepted query keys for report suite are: `rsid`, `rsids`, `reportSuiteId`, `reportSuite`
- Response format is an array of metric/dimension objects (Adobe v2 style), not a `{ "content": [...] }` wrapper

## Example report call

```bash
curl -X POST "http://localhost:8000/api/demo-global-co/reports" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer token-demo" \
  -d '{
    "rsid": "demo_rsid",
    "globalFilters": [{"type": "dateRange", "dateRange": "2026-01-01/2026-01-31"}],
    "dimension": "variables/page",
    "metricContainer": {
      "metrics": [
        {"id": "metrics/pageviews", "columnId": "0"},
        {"id": "metrics/visits", "columnId": "1"}
      ]
    },
    "settings": {"limit": 5, "page": 0}
  }'
```

GET variant:

```bash
curl "http://localhost:8000/api/demo-global-co/reports?rsid=demo_rsid&dimension=variables/page&metrics=metrics/pageviews,metrics/visits&limit=5&page=0" \
  -H "Authorization: Bearer token-demo"
```

## v1.4 compatibility examples

Get suites:

```bash
curl "http://localhost:8000/admin/1.4/rest?method=Company.GetReportSuites&access_token=token-demo"
```

Queue report:

```bash
curl -X POST "http://localhost:8000/admin/1.4/rest?method=Report.Queue&access_token=token-demo" \
  -H "Content-Type: application/json" \
  -d '{
    "reportDescription": {
      "reportSuiteID": "demo_rsid",
      "dateFrom": "2026-01-01",
      "dateTo": "2026-01-31",
      "metrics": [{"id": "pageviews"}],
      "elements": [{"id": "page"}],
      "top": 5
    }
  }'
```

Get status:

```bash
curl "http://localhost:8000/admin/1.4/rest?method=Report.GetStatus&reportID=700000001&access_token=token-demo"
```

Get report:

```bash
curl "http://localhost:8000/admin/1.4/rest?method=Report.Get&reportID=700000001&access_token=token-demo"
```

## Notes

- This is a functional mock for local development and testing.
- `/reports` now returns Adobe v2-style fields such as `columns.columnIds`, pagination flags, and `summaryData.totals`.
- Report metric values are random but deterministic for a given request shape (rsid/dimension/row/metrics).
- v1.4 methods implemented: `Company.GetReportSuites`, `Report.Queue`, `Report.GetStatus`, `Report.Get`.
- It does not replicate every Adobe Analytics 2.0 feature.
- Extend the in-memory dictionaries in `mock_adobe_analytics_server.py` to add custom suites, dimensions, metrics, and segment behavior.
