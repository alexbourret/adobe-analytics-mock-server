#!/usr/bin/env .venv/bin/python
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qsl

from fastapi import FastAPI, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Adobe Customer Journey Analytics Mock Server", version="0.2.0")


# -----------------------------
# Mock data
# -----------------------------


@dataclass(frozen=True)
class MockUser:
    id: int
    login: str
    full_name: str
    email: str


MOCK_COMPANIES: dict[str, dict[str, Any]] = {
    "demo-global-co": {
        "name": "Demo CJA Company",
        "dataViews": ["dv_demo_web", "dv_shop_web"],
    }
}

DEFAULT_BEARER_TOKEN = "token-demo"

MOCK_USERS = {
    DEFAULT_BEARER_TOKEN: MockUser(
        id=42,
        login="mock.user",
        full_name="Mock User",
        email="mock.user@example.com",
    )
}

MOCK_DATA_VIEWS: dict[str, dict[str, Any]] = {
    "dv_demo_web": {
        "id": "dv_demo_web",
        "name": "Demo Web Data View",
        "description": "Mock CJA data view for website journey analysis",
        "companyId": "demo-global-co",
        "owner": {
            "imsUserId": "mock.user@example.com",
            "ownerId": "mock.user@example.com",
            "name": "Mock User",
            "type": "imsUser",
        },
        "timezoneDesignator": "UTC",
    },
    "dv_shop_web": {
        "id": "dv_shop_web",
        "name": "Shop Web Data View",
        "description": "Mock CJA data view for commerce journey analysis",
        "companyId": "demo-global-co",
        "owner": {
            "imsUserId": "mock.user@example.com",
            "ownerId": "mock.user@example.com",
            "name": "Mock User",
            "type": "imsUser",
        },
        "timezoneDesignator": "UTC",
    },
}

MOCK_DIMENSIONS: dict[str, list[dict[str, Any]]] = {
    "dv_demo_web": [
        {
            "id": "variables/page",
            "name": "Page",
            "description": "Page name dimension",
            "dataSetType": "EVENT",
            "schemaType": "string",
            "sourceFieldType": "string",
            "schemaPath": "_experience.analytics.customDimensions.page",
            "type": "STRING",
            "hasData": True,
            "segmentable": True,
            "derivedFieldCompatible": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "multiValued": False,
        },
        {
            "id": "variables/evar1",
            "name": "Product",
            "description": "Product name",
            "dataSetType": "EVENT",
            "schemaType": "string",
            "sourceFieldType": "string",
            "schemaPath": "commerce.productViews.value",
            "type": "STRING",
            "hasData": True,
            "segmentable": True,
            "derivedFieldCompatible": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "multiValued": False,
        },
        {
            "id": "variables/daterangeday",
            "name": "Day",
            "description": "Day within the selected date range",
            "dataSetType": "EVENT",
            "schemaType": "date",
            "sourceFieldType": "datetime",
            "schemaPath": "timestamp",
            "type": "TIME",
            "hasData": True,
            "segmentable": False,
            "derivedFieldCompatible": False,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "multiValued": False,
        },
    ],
    "dv_shop_web": [
        {
            "id": "variables/page",
            "name": "Page",
            "description": "Page name dimension",
            "dataSetType": "EVENT",
            "schemaType": "string",
            "sourceFieldType": "string",
            "schemaPath": "_experience.analytics.customDimensions.page",
            "type": "STRING",
            "hasData": True,
            "segmentable": True,
            "derivedFieldCompatible": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "multiValued": False,
        },
        {
            "id": "variables/evar2",
            "name": "Campaign",
            "description": "Campaign tracking code",
            "dataSetType": "EVENT",
            "schemaType": "string",
            "sourceFieldType": "string",
            "schemaPath": "marketing.trackingCode",
            "type": "STRING",
            "hasData": True,
            "segmentable": True,
            "derivedFieldCompatible": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "multiValued": False,
        },
    ],
}

MOCK_METRICS: dict[str, list[dict[str, Any]]] = {
    "dv_demo_web": [
        {
            "id": "metrics/pageviews",
            "name": "Page Views",
            "description": "Total page views",
            "dataSetType": "EVENT",
            "sourceFieldType": "integer",
            "schemaType": "integer",
            "schemaPath": "_experience.analytics.event1to100.event1.value",
            "type": "int",
            "hasData": True,
            "derivedFieldCompatible": True,
            "precision": 0,
            "segmentable": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "polarity": "positive",
        },
        {
            "id": "metrics/visits",
            "name": "Sessions",
            "description": "Total sessions",
            "dataSetType": "EVENT",
            "sourceFieldType": "integer",
            "schemaType": "integer",
            "schemaPath": "session.id",
            "type": "int",
            "hasData": True,
            "derivedFieldCompatible": False,
            "precision": 0,
            "segmentable": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "polarity": "positive",
        },
        {
            "id": "metrics/visitors",
            "name": "People",
            "description": "Unique people",
            "dataSetType": "EVENT",
            "sourceFieldType": "integer",
            "schemaType": "integer",
            "schemaPath": "person.id",
            "type": "int",
            "hasData": True,
            "derivedFieldCompatible": False,
            "precision": 0,
            "segmentable": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "polarity": "positive",
        },
    ],
    "dv_shop_web": [
        {
            "id": "metrics/orders",
            "name": "Orders",
            "description": "Placed orders",
            "dataSetType": "EVENT",
            "sourceFieldType": "integer",
            "schemaType": "integer",
            "schemaPath": "commerce.purchases.value",
            "type": "int",
            "hasData": True,
            "derivedFieldCompatible": True,
            "precision": 0,
            "segmentable": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "polarity": "positive",
        },
        {
            "id": "metrics/revenue",
            "name": "Revenue",
            "description": "Total revenue",
            "dataSetType": "EVENT",
            "sourceFieldType": "number",
            "schemaType": "number",
            "schemaPath": "commerce.order.priceTotal",
            "type": "currency",
            "hasData": True,
            "derivedFieldCompatible": True,
            "precision": 2,
            "segmentable": True,
            "favorite": False,
            "approved": True,
            "hidden": False,
            "polarity": "positive",
        },
    ],
}

MOCK_SEGMENTS = [
    {
        "id": "s300000_00000000000001",
        "name": "All People",
        "description": "All people in the data view",
        "rsid": "dv_demo_web",
        "reportSuiteName": "Demo Web Data View",
        "definition": {
            "container": {"func": "segment", "context": "person"},
            "func": "segment-def",
            "version": [1, 0, 0],
        },
    },
    {
        "id": "s300000_00000000000002",
        "name": "Mobile Traffic",
        "description": "Traffic from mobile devices",
        "rsid": "dv_shop_web",
        "reportSuiteName": "Shop Web Data View",
        "definition": {
            "container": {
                "func": "segment",
                "context": "events",
                "pred": {
                    "func": "exists",
                    "description": "Mobile device type exists",
                    "val": {"func": "attr", "name": "variables/mobiledevicetype"},
                },
            },
            "func": "segment-def",
            "version": [1, 0, 0],
        },
    },
]

MOCK_CALCULATED_METRICS = [
    {
        "id": "cm300000_00000001",
        "dataId": "dv_shop_web",
        "name": "Conversion Rate",
        "description": "Orders divided by sessions",
        "type": "percent",
        "precision": 2,
        "polarity": "positive",
    }
]


# -----------------------------
# Request/response models
# -----------------------------


class GlobalFilter(BaseModel):
    model_config = ConfigDict(extra="allow")
    type: str = "dateRange"
    dateRange: str | None = None


class MetricContainerMetric(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    columnId: str | None = None


class MetricContainer(BaseModel):
    model_config = ConfigDict(extra="allow")
    metrics: list[MetricContainerMetric]


class ReportSettings(BaseModel):
    model_config = ConfigDict(extra="allow")
    limit: int = 50
    page: int = 0


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    rsid: str | None = None
    globalFilters: list[GlobalFilter] = Field(default_factory=list)
    dimension: str = "variables/page"
    metricContainer: MetricContainer
    settings: ReportSettings = Field(default_factory=ReportSettings)


# -----------------------------
# Helpers
# -----------------------------


def validate_auth(authorization: str | None) -> MockUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")

    token = authorization.removeprefix("Bearer ").strip()
    user = MOCK_USERS.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid access token")
    return user


def validate_company(company_id: str) -> dict[str, Any]:
    company = MOCK_COMPANIES.get(company_id)
    if not company:
        raise HTTPException(status_code=404, detail=f"Unknown company: {company_id}")
    return company


def validate_data_view(data_view_id: str) -> dict[str, Any]:
    data_view = MOCK_DATA_VIEWS.get(data_view_id)
    if not data_view:
        raise HTTPException(status_code=404, detail=f"Unknown data view: {data_view_id}")
    return data_view


def parse_metric_columns(metrics: list[MetricContainerMetric]) -> tuple[list[str], list[str]]:
    metric_ids = [metric.id for metric in metrics]
    if not metric_ids:
        raise HTTPException(status_code=400, detail="metricContainer.metrics must include at least one metric")

    used_column_ids: set[str] = set()
    column_ids: list[str] = []
    for idx, metric in enumerate(metrics):
        column_id = metric.columnId if metric.columnId is not None else str(idx)
        if column_id in used_column_ids:
            raise HTTPException(status_code=400, detail=f"Duplicate metric columnId: {column_id}")
        used_column_ids.add(column_id)
        column_ids.append(column_id)
    return metric_ids, column_ids


def _dimension_value(dimension: str, row_index: int) -> str:
    if dimension.endswith("daterangeday"):
        day = (row_index % 28) + 1
        month = ((row_index // 28) % 12) + 1
        year = 2025 + (row_index // 336)
        return f"{year:04d}-{month:02d}-{day:02d}"
    return f"{dimension.split('/')[-1]}_{row_index + 1}"


def generate_report_rows(
    data_view_id: str,
    dimension: str,
    metric_ids: list[str],
    page: int,
    limit: int,
    total_elements: int = 250,
) -> tuple[list[dict[str, Any]], int]:
    if limit <= 0:
        raise HTTPException(status_code=400, detail="settings.limit must be greater than 0")
    if page < 0:
        raise HTTPException(status_code=400, detail="settings.page must be greater than or equal to 0")

    start = page * limit
    end = min(total_elements, start + limit)
    if start >= total_elements:
        return [], total_elements

    rows: list[dict[str, Any]] = []
    for row_index in range(start, end):
        rng = random.Random(f"{data_view_id}|{dimension}|{row_index}|{'|'.join(metric_ids)}")
        data = []
        for metric_pos, _metric_id in enumerate(metric_ids):
            base = rng.randint(50, 5000)
            value = base + (metric_pos * 17)
            data.append(float(value))
        rows.append(
            {
                "itemId": str(row_index + 1),
                "value": _dimension_value(dimension, row_index),
                "data": data,
            }
        )
    return rows, total_elements


def build_report_response(
    dimension: str,
    column_ids: list[str],
    rows: list[dict[str, Any]],
    page: int,
    limit: int,
    total_elements: int,
) -> dict[str, Any]:
    total_pages = math.ceil(total_elements / limit) if limit > 0 else 1
    return {
        "totalPages": total_pages,
        "firstPage": page == 0,
        "lastPage": (page + 1) >= total_pages,
        "numberOfElements": len(rows),
        "number": page,
        "totalElements": total_elements,
        "columns": {
            "dimension": {"id": dimension, "type": "string"},
            "columnIds": column_ids,
        },
        "summaryData": {
            "totals": [sum(row["data"][idx] for row in rows) for idx, _ in enumerate(column_ids)],
            "filteredTotals": [sum(row["data"][idx] for row in rows) for idx, _ in enumerate(column_ids)],
        },
        "rows": rows,
    }


def build_page_response(content: list[dict[str, Any]], page: int = 0, limit: int | None = None) -> dict[str, Any]:
    total_elements = len(content)
    size = total_elements if limit is None else min(limit, total_elements)
    total_pages = 1 if limit in (None, 0) else math.ceil(total_elements / limit)
    return {
        "content": content,
        "totalElements": total_elements,
        "totalPages": total_pages,
        "number": page,
        "numberOfElements": len(content),
        "firstPage": page == 0,
        "lastPage": True if limit is None else ((page + 1) >= total_pages),
        "sort": None,
        "size": size,
    }


# -----------------------------
# Endpoints
# -----------------------------


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "adobe-cja-mock"}


@app.post("/ims/token/v3")
async def ims_token_v3(request: Request) -> dict[str, Any]:
    """
    Minimal IMS OAuth token endpoint for local integrations.
    Accepts either application/json or form-encoded bodies and always returns
    a stable bearer token recognized by this mock server.
    """
    content_type = request.headers.get("content-type", "")
    payload: dict[str, Any] = {}

    body = await request.body()
    if "application/json" in content_type:
        try:
            maybe_payload = json.loads(body.decode("utf-8") if body else "{}")
            if isinstance(maybe_payload, dict):
                payload = maybe_payload
        except Exception:
            payload = {}
    elif "application/x-www-form-urlencoded" in content_type or not content_type:
        decoded = body.decode("utf-8") if body else ""
        payload = dict(parse_qsl(decoded, keep_blank_values=True))
    elif "multipart/form-data" in content_type:
        raise HTTPException(
            status_code=400,
            detail="multipart/form-data is not supported by this mock; use x-www-form-urlencoded or application/json",
        )

    grant_type = str(payload.get("grant_type", "")).strip()
    if grant_type and grant_type not in {"client_credentials", "urn:ietf:params:oauth:grant-type:jwt-bearer"}:
        raise HTTPException(status_code=400, detail=f"Unsupported grant_type: {grant_type}")

    return {
        "access_token": DEFAULT_BEARER_TOKEN,
        "token_type": "bearer",
        "expires_in": 86400,
    }


@app.get("/discovery/me")
def discovery_me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user = validate_auth(authorization)
    companies = [
        {
            "globalCompanyId": company_id,
            "companyName": info["name"],
            "apiRateLimitPolicy": "aa_api_tier10_tp",
        }
        for company_id, info in MOCK_COMPANIES.items()
    ]
    return {
        "imsUserId": str(user.id),
        "imsOrgId": "MOCK_ORG@AdobeOrg",
        "login": user.login,
        "name": user.full_name,
        "email": user.email,
        "companies": companies,
    }


@app.get("/users/me")
def users_me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user = validate_auth(authorization)
    return {
        "id": user.id,
        "login": user.login,
        "fullName": user.full_name,
        "email": user.email,
    }


@app.get("/data/dataviews")
def list_data_views(
    limit: int = 50,
    page: int = 0,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    all_data_views = list(MOCK_DATA_VIEWS.values())
    start = page * limit
    end = start + limit
    return build_page_response(all_data_views[start:end], page=page, limit=limit)


@app.get("/data/dataviews/{data_view_id}")
def get_data_view(data_view_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    validate_auth(authorization)
    return validate_data_view(data_view_id)


@app.get("/data/dataviews/{data_view_id}/dimensions")
def list_dimensions(
    data_view_id: str,
    includeType: str | None = None,
    expansion: str | None = None,
    locale: str | None = None,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    validate_data_view(data_view_id)
    _ = includeType, expansion, locale
    return build_page_response(MOCK_DIMENSIONS.get(data_view_id, []))


@app.get("/data/dataviews/{data_view_id}/dimensions/{dimension_id:path}")
def get_dimension(
    data_view_id: str,
    dimension_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    validate_data_view(data_view_id)
    for dimension in MOCK_DIMENSIONS.get(data_view_id, []):
        if dimension["id"] == dimension_id:
            return dimension
    raise HTTPException(status_code=404, detail=f"Unknown dimension: {dimension_id}")


@app.get("/data/dataviews/{data_view_id}/metrics")
def list_metrics(
    data_view_id: str,
    includeType: str | None = None,
    expansion: str | None = None,
    locale: str | None = None,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    validate_data_view(data_view_id)
    _ = includeType, expansion, locale
    return build_page_response(MOCK_METRICS.get(data_view_id, []))


@app.get("/data/dataviews/{data_view_id}/metrics/{metric_id}")
def get_metric(
    data_view_id: str,
    metric_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    validate_data_view(data_view_id)
    normalized_metric_id = metric_id if metric_id.startswith("metrics/") else f"metrics/{metric_id}"
    for metric in MOCK_METRICS.get(data_view_id, []):
        if metric["id"] == normalized_metric_id:
            return metric
    raise HTTPException(status_code=404, detail=f"Unknown metric: {normalized_metric_id}")


@app.get("/segments")
def list_segments(
    rsids: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    validate_auth(authorization)
    data_view_ids = {item.strip() for item in rsids.split(",")} if rsids else set()
    if data_view_ids:
        for data_view_id in data_view_ids:
            validate_data_view(data_view_id)
    return [
        segment for segment in MOCK_SEGMENTS
        if not data_view_ids or segment.get("rsid") in data_view_ids
    ]


@app.get("/calculatedmetrics")
def list_calculated_metrics(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    validate_auth(authorization)
    return build_page_response(MOCK_CALCULATED_METRICS)


@app.post("/reports")
def run_report(
    body: ReportRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    if not body.rsid:
        raise HTTPException(status_code=400, detail="Missing rsid (data view ID)")
    validate_data_view(body.rsid)

    metric_ids, column_ids = parse_metric_columns(body.metricContainer.metrics)
    rows, total_elements = generate_report_rows(
        data_view_id=body.rsid,
        dimension=body.dimension,
        metric_ids=metric_ids,
        page=body.settings.page,
        limit=body.settings.limit,
    )
    return build_report_response(
        dimension=body.dimension,
        column_ids=column_ids,
        rows=rows,
        page=body.settings.page,
        limit=body.settings.limit,
        total_elements=total_elements,
    )


@app.get("/reports")
def get_report(
    rsid: str | None = None,
    dimension: str = "variables/page",
    metrics: str = "metrics/pageviews",
    limit: int = 50,
    page: int = 0,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    if not rsid:
        raise HTTPException(status_code=400, detail="Missing rsid (data view ID)")
    validate_data_view(rsid)

    metric_ids = [m.strip() for m in metrics.split(",") if m.strip()]
    if not metric_ids:
        raise HTTPException(status_code=400, detail="At least one metric must be provided")

    metric_container = [MetricContainerMetric(id=metric_id, columnId=str(idx)) for idx, metric_id in enumerate(metric_ids)]
    parsed_metric_ids, column_ids = parse_metric_columns(metric_container)
    rows, total_elements = generate_report_rows(
        data_view_id=rsid,
        dimension=dimension,
        metric_ids=parsed_metric_ids,
        page=page,
        limit=limit,
    )
    return build_report_response(
        dimension=dimension,
        column_ids=column_ids,
        rows=rows,
        page=page,
        limit=limit,
        total_elements=total_elements,
    )


@app.get("/reports/top-items")
def top_items(
    rsid: str,
    dimension: str,
    limit: int = 5,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    validate_data_view(rsid)

    rows, _ = generate_report_rows(
        data_view_id=rsid,
        dimension=dimension,
        metric_ids=["metrics/occurrences"],
        page=0,
        limit=limit,
        total_elements=max(limit, 10),
    )
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "rsid": rsid,
        "dimension": dimension,
        "rows": rows,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("mock_adobe_analytics_cja_server:app", host="0.0.0.0", port=3001, reload=True)
