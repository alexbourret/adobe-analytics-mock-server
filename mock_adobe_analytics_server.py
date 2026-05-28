#!/usr/bin/env .venv/bin/python
from __future__ import annotations

import math
import random
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qsl

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Adobe Analytics v2.0 Mock Server", version="0.1.0")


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
        "name": "Demo Analytics Company",
        "rsids": ["demo_rsid", "shop_rsid"],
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

MOCK_DIMENSIONS: dict[str, list[dict[str, Any]]] = {
    "demo_rsid": [
        {
            "id": "variables/page",
            "title": "Page",
            "name": "Page",
            "type": "string",
            "category": "Site Content",
            "support": ["oberon", "dataWarehouse"],
            "pathable": True,
            "segmentable": True,
            "reportable": ["oberon"],
            "classifiable": False,
            "allowedForReporting": True,
        },
        {
            "id": "variables/evar1",
            "title": "Product",
            "name": "Product",
            "type": "string",
            "category": "Conversion",
            "support": ["oberon", "dataWarehouse"],
            "pathable": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "classifiable": True,
            "allowedForReporting": True,
        },
        {
            "id": "variables/daterangeday",
            "title": "Date",
            "name": "Date",
            "type": "time",
            "category": "Time",
            "support": ["oberon", "dataWarehouse"],
            "pathable": False,
            "segmentable": False,
            "reportable": ["oberon"],
            "classifiable": False,
            "allowedForReporting": True,
        },
    ],
    "shop_rsid": [
        {
            "id": "variables/page",
            "title": "Page",
            "name": "Page",
            "type": "string",
            "category": "Site Content",
            "support": ["oberon", "dataWarehouse"],
            "pathable": True,
            "segmentable": True,
            "reportable": ["oberon"],
            "classifiable": False,
            "allowedForReporting": True,
        },
        {
            "id": "variables/evar2",
            "title": "Campaign",
            "name": "Campaign",
            "type": "string",
            "category": "Traffic Sources",
            "support": ["oberon", "dataWarehouse"],
            "pathable": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "classifiable": True,
            "allowedForReporting": True,
        },
    ],
}

MOCK_METRICS: dict[str, list[dict[str, Any]]] = {
    "demo_rsid": [
        {
            "id": "metrics/pageviews",
            "title": "Page Views",
            "name": "Page Views",
            "type": "int",
            "category": "Traffic",
            "support": ["oberon", "dataWarehouse"],
            "allocation": True,
            "precision": 0,
            "calculated": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "polarity": "positive",
            "allowedForReporting": True,
        },
        {
            "id": "metrics/visits",
            "title": "Visits",
            "name": "Visits",
            "type": "int",
            "category": "Traffic",
            "support": ["oberon", "dataWarehouse"],
            "allocation": True,
            "precision": 0,
            "calculated": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "polarity": "positive",
            "allowedForReporting": True,
        },
        {
            "id": "metrics/visitors",
            "title": "Unique Visitors",
            "name": "Unique Visitors",
            "type": "int",
            "category": "Traffic",
            "support": ["oberon", "dataWarehouse"],
            "allocation": True,
            "precision": 0,
            "calculated": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "polarity": "positive",
            "allowedForReporting": True,
        },
    ],
    "shop_rsid": [
        {
            "id": "metrics/orders",
            "title": "Orders",
            "name": "Orders",
            "type": "int",
            "category": "Conversion",
            "support": ["oberon", "dataWarehouse"],
            "allocation": True,
            "precision": 0,
            "calculated": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "polarity": "positive",
            "allowedForReporting": True,
        },
        {
            "id": "metrics/revenue",
            "title": "Revenue",
            "name": "Revenue",
            "type": "currency",
            "category": "Conversion",
            "support": ["oberon", "dataWarehouse"],
            "allocation": True,
            "precision": 2,
            "calculated": False,
            "segmentable": True,
            "reportable": ["oberon"],
            "polarity": "positive",
            "allowedForReporting": True,
        },
    ],
}

MOCK_SEGMENTS = [
    {
        "id": "s300000_00000000000001",
        "name": "All Visits",
        "definition": "container::all"
    },
    {
        "id": "s300000_00000000000002",
        "name": "Mobile Traffic",
        "definition": "deviceType == mobile"
    },
]

MOCK_CALCULATED_METRICS = [
    {
        "id": "cm300000_00000001",
        "name": "Conversion Rate",
        "formula": "orders / visits"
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


def validate_rsid(company: dict[str, Any], rsid: str) -> None:
    if rsid not in company["rsids"]:
        raise HTTPException(status_code=400, detail=f"RSID '{rsid}' not allowed for this company")


def resolve_company_from_report_id(report_id: str) -> tuple[str, dict[str, Any]]:
    # Compatibility helper for integrations that pass either globalCompanyId or an RSID as report_id.
    company = MOCK_COMPANIES.get(report_id)
    if company:
        return report_id, company

    for company_id, info in MOCK_COMPANIES.items():
        if report_id in info["rsids"]:
            return company_id, info

    raise HTTPException(status_code=404, detail=f"Unknown report id: {report_id}")


def resolve_company_and_rsid_from_path_or_query(
    company_or_report_id: str,
    rsid: str | None = None,
    rsids: str | None = None,
    report_suite_id: str | None = None,
    report_suite: str | None = None,
) -> tuple[str, dict[str, Any], str]:
    # Accept common client param names for the same concept.
    requested_rsid = rsid or rsids or report_suite_id or report_suite

    try:
        company = validate_company(company_or_report_id)
        company_id = company_or_report_id
        if not requested_rsid:
            raise HTTPException(status_code=400, detail="Missing rsid (or rsids/reportSuiteId/reportSuite)")
        validate_rsid(company, requested_rsid)
        return company_id, company, requested_rsid
    except HTTPException as exc:
        if exc.status_code != 404:
            raise

    # If path value is not a company, allow RSID-style report id in path.
    resolved_company_id, company = resolve_company_from_report_id(company_or_report_id)
    resolved_rsid = requested_rsid or (
        company_or_report_id if company_or_report_id in company["rsids"] else None
    )
    if not resolved_rsid:
        raise HTTPException(status_code=400, detail="Missing rsid (or rsids/reportSuiteId/reportSuite)")
    validate_rsid(company, resolved_rsid)
    return resolved_company_id, company, resolved_rsid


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
    rsid: str,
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
        rng = random.Random(f"{rsid}|{dimension}|{row_index}|{'|'.join(metric_ids)}")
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
            "dimension": {"id": dimension},
            "columnIds": column_ids,
        },
        "summaryData": {
            "totals": [sum(row["data"][idx] for row in rows) for idx, _ in enumerate(column_ids)],
            "filteredTotals": [sum(row["data"][idx] for row in rows) for idx, _ in enumerate(column_ids)],
        },
        "rows": rows,
    }


# -----------------------------
# Endpoints
# -----------------------------

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "adobe-analytics-v2-mock"}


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

    # Optional guardrail for integrations expecting OAuth semantics.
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


@app.get("/api/{global_company_id}/users/me")
def users_me(global_company_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user = validate_auth(authorization)
    company = validate_company(global_company_id)
    return {
        "id": user.id,
        "login": user.login,
        "fullName": user.full_name,
        "email": user.email,
        "companyId": global_company_id,
        "companyName": company["name"],
    }


@app.get("/api/{global_company_id}/collections/suites")
def list_report_suites(global_company_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    validate_auth(authorization)
    company = validate_company(global_company_id)

    content = [{"name": rsid, "rsid": rsid, "parentRsid": None} for rsid in company["rsids"]]
    return {"totalElements": len(content), "numberOfElements": len(content), "content": content}


@app.get("/api/{report_id}/reportsuites/collections/suites")
def list_report_suites_by_report_id(report_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    validate_auth(authorization)
    resolved_company_id, company = resolve_company_from_report_id(report_id)
    content = [{"name": rsid, "rsid": rsid, "parentRsid": None} for rsid in company["rsids"]]
    return {
        "reportId": report_id,
        "resolvedGlobalCompanyId": resolved_company_id,
        "totalElements": len(content),
        "numberOfElements": len(content),
        "content": content,
    }


@app.get("/api/{global_company_id}/dimensions")
def list_dimensions(
    global_company_id: str,
    rsid: str | None = None,
    rsids: str | None = None,
    reportSuiteId: str | None = None,
    reportSuite: str | None = None,
    segmentable: bool | None = None,
    reportable: bool | None = None,
    classifiable: bool | None = None,
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    validate_auth(authorization)
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(
        global_company_id,
        rsid=rsid,
        rsids=rsids,
        report_suite_id=reportSuiteId,
        report_suite=reportSuite,
    )

    dimensions = MOCK_DIMENSIONS.get(resolved_rsid, [])
    if segmentable is not None:
        dimensions = [d for d in dimensions if bool(d.get("segmentable")) is segmentable]
    if reportable is not None:
        dimensions = [d for d in dimensions if (len(d.get("reportable", [])) > 0) is reportable]
    if classifiable is not None:
        dimensions = [d for d in dimensions if bool(d.get("classifiable")) is classifiable]
    return dimensions


@app.get("/api/{global_company_id}/metrics")
def list_metrics(
    global_company_id: str,
    rsid: str | None = None,
    rsids: str | None = None,
    reportSuiteId: str | None = None,
    reportSuite: str | None = None,
    segmentable: bool | None = None,
    reportable: bool | None = None,
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    validate_auth(authorization)
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(
        global_company_id,
        rsid=rsid,
        rsids=rsids,
        report_suite_id=reportSuiteId,
        report_suite=reportSuite,
    )

    metrics = MOCK_METRICS.get(resolved_rsid, [])
    if segmentable is not None:
        metrics = [m for m in metrics if bool(m.get("segmentable")) is segmentable]
    if reportable is not None:
        metrics = [m for m in metrics if (len(m.get("reportable", [])) > 0) is reportable]
    return metrics


@app.get("/api/{global_company_id}/segments")
def list_segments(global_company_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    print("ALX:01")
    validate_auth(authorization)
    validate_company(global_company_id)
    return {
        "totalElements": len(MOCK_SEGMENTS),
        "numberOfElements": len(MOCK_SEGMENTS),
        "content": MOCK_SEGMENTS,
    }


@app.get("/api/{global_company_id}/calculatedmetrics")
def list_calculated_metrics(global_company_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    validate_auth(authorization)
    validate_company(global_company_id)
    return {
        "totalElements": len(MOCK_CALCULATED_METRICS),
        "numberOfElements": len(MOCK_CALCULATED_METRICS),
        "content": MOCK_CALCULATED_METRICS,
    }


@app.post("/api/{global_company_id}/reports")
def run_report(
    global_company_id: str,
    body: ReportRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(
        global_company_id,
        rsid=body.rsid,
    )

    metric_ids, column_ids = parse_metric_columns(body.metricContainer.metrics)
    rows, total_elements = generate_report_rows(
        rsid=resolved_rsid,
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


@app.get("/api/{global_company_id}/reports")
def get_report(
    global_company_id: str,
    rsid: str | None = None,
    dimension: str = "variables/page",
    metrics: str = "metrics/pageviews",
    limit: int = 50,
    page: int = 0,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(
        global_company_id,
        rsid=rsid,
    )

    metric_ids = [m.strip() for m in metrics.split(",") if m.strip()]
    if not metric_ids:
        raise HTTPException(status_code=400, detail="At least one metric must be provided")

    metric_container = [MetricContainerMetric(id=metric_id, columnId=str(idx)) for idx, metric_id in enumerate(metric_ids)]
    parsed_metric_ids, column_ids = parse_metric_columns(metric_container)
    rows, total_elements = generate_report_rows(
        rsid=resolved_rsid,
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


@app.get("/api/{global_company_id}/reports/top-items")
def top_items(
    global_company_id: str,
    rsid: str,
    dimension: str,
    limit: int = 5,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth(authorization)
    company = validate_company(global_company_id)
    validate_rsid(company, rsid)

    rows, _ = generate_report_rows(
        rsid=rsid,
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

    uvicorn.run("mock_adobe_analytics_server:app", host="0.0.0.0", port=3001, reload=True)
