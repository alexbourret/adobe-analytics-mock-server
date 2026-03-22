from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import count
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Adobe Analytics Mock Server", version="0.2.0")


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

MOCK_USERS = {
    "token-demo": MockUser(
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
        "definition": "container::all",
    },
    {
        "id": "s300000_00000000000002",
        "name": "Mobile Traffic",
        "definition": "deviceType == mobile",
    },
]

MOCK_CALCULATED_METRICS = [
    {
        "id": "cm300000_00000001",
        "name": "Conversion Rate",
        "formula": "orders / visits",
    }
]

V1_REPORT_ID_COUNTER = count(start=700000001)
V1_REPORT_JOBS: dict[int, dict[str, Any]] = {}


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

def _validate_token(token: str | None) -> MockUser:
    if not token:
        raise HTTPException(status_code=401, detail="Missing access token")
    user = MOCK_USERS.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid access token")
    return user


def validate_auth(authorization: str | None) -> MockUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return _validate_token(token)


def validate_auth_compat(authorization: str | None, access_token: str | None) -> MockUser:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        return _validate_token(token)
    return _validate_token(access_token)


def validate_company(company_id: str) -> dict[str, Any]:
    company = MOCK_COMPANIES.get(company_id)
    if not company:
        raise HTTPException(status_code=404, detail=f"Unknown company: {company_id}")
    return company


def validate_rsid(company: dict[str, Any], rsid: str) -> None:
    if rsid not in company["rsids"]:
        raise HTTPException(status_code=400, detail=f"RSID '{rsid}' not allowed for this company")


def resolve_company_from_report_id(report_id: str) -> tuple[str, dict[str, Any]]:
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


def _v1_to_v2_dimension(element_id: str | None) -> str:
    mapping = {
        "page": "variables/page",
        "day": "variables/daterangeday",
        "evar1": "variables/evar1",
        "evar2": "variables/evar2",
    }
    if not element_id:
        return "variables/page"
    return mapping.get(element_id, element_id if element_id.startswith("variables/") else f"variables/{element_id}")


def _v1_to_v2_metric(metric_id: str | None) -> str:
    if not metric_id:
        return "metrics/pageviews"
    if metric_id.startswith("metrics/"):
        return metric_id
    return f"metrics/{metric_id}"


def build_v1_report_payload(report_description: dict[str, Any]) -> dict[str, Any]:
    rsid = report_description.get("reportSuiteID") or report_description.get("rsid") or "demo_rsid"
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query("demo-global-co", rsid=rsid)

    elements = report_description.get("elements") or [{"id": "page"}]
    element_id = (elements[0] or {}).get("id", "page") if isinstance(elements, list) else "page"
    dimension = _v1_to_v2_dimension(element_id)

    metrics_input = report_description.get("metrics") or [{"id": "pageviews"}]
    metric_ids = [_v1_to_v2_metric(metric.get("id")) for metric in metrics_input if isinstance(metric, dict)]
    if not metric_ids:
        metric_ids = ["metrics/pageviews"]

    page = int(report_description.get("page", 0) or 0)
    limit = int(report_description.get("top", 50) or 50)
    rows, total_elements = generate_report_rows(
        rsid=resolved_rsid,
        dimension=dimension,
        metric_ids=metric_ids,
        page=page,
        limit=limit,
        total_elements=200,
    )

    data = [{"name": row["value"], "counts": [str(int(v)) for v in row["data"]]} for row in rows]
    totals = [str(sum(int(r["counts"][idx]) for r in data)) for idx, _ in enumerate(metric_ids)]

    return {
        "report": {
            "type": report_description.get("reportType", "ranked"),
            "reportSuite": {"id": resolved_rsid},
            "period": report_description.get("date")
            or f"{report_description.get('dateFrom', '2026-01-01')} to {report_description.get('dateTo', '2026-01-31')}",
            "elements": [{"id": element_id, "name": element_id.replace("_", " ").title()}],
            "metrics": [{"id": m.removeprefix("metrics/")} for m in metric_ids],
            "totals": totals,
            "data": data,
            "page": page,
            "totalPages": math.ceil(total_elements / limit) if limit > 0 else 1,
        }
    }


def _parse_v1_embedded_json(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        import json

        return json.loads(value)
    return {}


async def _extract_v1_payload(request: Request) -> dict[str, Any]:
    payload: dict[str, Any] = {}

    if request.method == "POST":
        content_type = (request.headers.get("content-type") or "").lower()
        if "application/json" in content_type:
            try:
                parsed = await request.json()
                if isinstance(parsed, dict):
                    payload.update(parsed)
            except Exception:
                pass
        else:
            form = await request.form()
            payload.update(dict(form))

    for key, value in request.query_params.items():
        payload.setdefault(key, value)
    return payload


# -----------------------------
# Endpoints
# -----------------------------

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "adobe-analytics-mock", "apis": "v2.0,v1.4"}


@app.api_route("/ims/token/v3", methods=["GET", "POST"])
def ims_token_v3() -> dict[str, Any]:
    return {
        "access_token": "token-demo",
        "token_type": "bearer",
        "expires_in": 86399,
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
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(global_company_id, rsid=body.rsid)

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
    _, _, resolved_rsid = resolve_company_and_rsid_from_path_or_query(global_company_id, rsid=rsid)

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


# -----------------------------
# Adobe Analytics v1.4 compatibility
# -----------------------------

@app.api_route("/admin/1.4/rest", methods=["GET", "POST"])
async def v14_rest(
    request: Request,
    method: str,
    access_token: str | None = None,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    validate_auth_compat(authorization, access_token)
    payload = await _extract_v1_payload(request)

    method_name = method.strip()

    if method_name == "Company.GetReportSuites":
        company = validate_company("demo-global-co")
        suites = [
            {
                "rsid": rsid,
                "site_title": f"Mock Suite {idx + 1}",
                "site_title_v14": f"Mock Suite {idx + 1}",
            }
            for idx, rsid in enumerate(company["rsids"])
        ]
        return {"report_suites": suites}

    if method_name == "Report.Queue":
        report_description = _parse_v1_embedded_json(payload.get("reportDescription"))
        if not report_description:
            report_description = _parse_v1_embedded_json(payload)

        report_id = next(V1_REPORT_ID_COUNTER)
        V1_REPORT_JOBS[report_id] = {
            "status": "done",
            "description": report_description,
            "createdAt": datetime.now(UTC).isoformat(),
        }
        return {"reportID": report_id}

    if method_name == "Report.GetStatus":
        report_id_raw = payload.get("reportID") or payload.get("reportId")
        if report_id_raw is None:
            raise HTTPException(status_code=400, detail="Missing reportID")

        report_id = int(report_id_raw)
        job = V1_REPORT_JOBS.get(report_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Unknown reportID: {report_id}")

        return {
            "reportID": report_id,
            "status": job["status"],
        }

    if method_name == "Report.Get":
        report_id_raw = payload.get("reportID") or payload.get("reportId")
        if report_id_raw is None:
            raise HTTPException(status_code=400, detail="Missing reportID")

        report_id = int(report_id_raw)
        job = V1_REPORT_JOBS.get(report_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Unknown reportID: {report_id}")

        return build_v1_report_payload(job["description"])

    raise HTTPException(status_code=400, detail=f"Unsupported v1.4 method: {method_name}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("mock_adobe_analytics_server:app", host="0.0.0.0", port=8000, reload=True)
