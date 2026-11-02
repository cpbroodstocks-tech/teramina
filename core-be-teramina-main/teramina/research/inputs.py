"""Read-only spreadsheet adapters and deterministic observation validation."""
import hashlib
import json
import math
import os
import re
from datetime import date, datetime
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.datetime import from_excel

from .schemas import MEASUREMENT_STATUSES, METRICS, Mapping

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 32
MAX_CELLS = 160000


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def scalar(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    return str(value)


def read_excel(content: bytes, filename: str):
    if not filename.lower().endswith(".xlsx") or not content or len(content) > MAX_BYTES:
        raise ValueError("Upload a non-empty .xlsx workbook of at most 5 MB")
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(info.file_size for info in archive.infolist()) > 30 * MAX_BYTES:
                raise ValueError("Workbook expands beyond the supported size")
            if any("vbaproject" in name.lower() for name in archive.namelist()):
                raise ValueError("Macro-enabled workbooks are not supported")
        formulas = load_workbook(BytesIO(content), read_only=True, data_only=False, keep_links=False)
        values = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, KeyError, OSError, ParseError) as exc:
        raise ValueError("Invalid Excel workbook") from exc
    tables, cell_count = [], 0
    try:
        if len(formulas.worksheets) > 12:
            raise ValueError("Use a workbook with at most 12 tabs")
        for sheet in formulas.worksheets:
            if sheet.max_row > MAX_ROWS or sheet.max_column > MAX_COLUMNS:
                raise ValueError("Each tab supports at most 5,000 rows and 32 columns")
            rows = []
            cached_rows = values[sheet.title].iter_rows()
            for cells, cached in zip(sheet.iter_rows(), cached_rows):
                row = []
                for cell, cache in zip(cells, cached):
                    cell_count += 1
                    if cell_count > MAX_CELLS:
                        raise ValueError("Workbook has too many cells")
                    formula = str(cell.value) if cell.data_type == "f" else None
                    value = cache.value if formula else cell.value
                    row.append({"value": scalar(value), "formula": formula,
                                "error": cell.data_type == "e" or cache.data_type == "e"})
                rows.append(row)
            tables.append({"name": sheet.title, "rows": rows})
    finally:
        formulas.close()
        values.close()
    if len(json.dumps(tables).encode()) > MAX_BYTES:
        raise ValueError("Parsed workbook exceeds the 5 MB research snapshot limit")
    return tables


def read_google_sheet(spreadsheet_id, sheet, service=None):
    if service is None:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if not path:
            raise ValueError("Google Sheets credentials are not configured on this server")
        credentials = service_account.Credentials.from_service_account_file(
            path, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
        service = build("sheets", "v4", credentials=credentials)
    # One request returns formulas and evaluated values from the same read.
    escaped = sheet.replace("'", "''")
    response = service.spreadsheets().get(
        spreadsheetId=spreadsheet_id, ranges=[f"'{escaped}'!A1:AF5001"],
        fields="spreadsheetId,sheets(properties(title),data(startRow,startColumn,rowData(values(userEnteredValue,effectiveValue,effectiveFormat(numberFormat)))))",
    ).execute()
    tables = []
    for tab in response.get("sheets", []):
        rows = []
        for grid in tab.get("data", []):
            for source_row in grid.get("rowData", []):
                row = []
                for cell in source_row.get("values", []):
                    entered = cell.get("userEnteredValue", {})
                    effective = cell.get("effectiveValue", {})
                    value = next(iter(effective.values()), None)
                    error = "errorValue" in effective
                    if cell.get("effectiveFormat", {}).get("numberFormat", {}).get("type") in {"DATE", "DATE_TIME"}:
                        if isinstance(value, (int, float)):
                            value = from_excel(value)
                    row.append({"value": scalar(value), "formula": entered.get("formulaValue"), "error": error})
                rows.append(row)
        if len(rows) > MAX_ROWS:
            raise ValueError("Sheet exceeds 5,000 rows; use a smaller research tab")
        tables.append({"name": tab["properties"]["title"], "rows": rows})
    if not tables:
        raise ValueError("No sheet data found")
    if len(json.dumps(tables).encode()) > MAX_BYTES:
        raise ValueError("Sheet exceeds the 5 MB research snapshot limit")
    return tables


def number(value, decimal_separator):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a measurement")
    if isinstance(value, str):
        value = value.strip()
        pattern = r"[+-]?\d+(?:[.,]\d+)?"
        if not re.fullmatch(pattern, value):
            raise ValueError("Use a number without thousands separators or unit text")
        other = "," if decimal_separator == "." else "."
        if other in value:
            raise ValueError("Decimal separator does not match the mapping")
        value = value.replace(",", ".")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Measurement must be finite")
    return result


def map_observations(tables, mapping: Mapping):
    table = next((t for t in tables if t["name"] == mapping.sheet), None)
    if table is None:
        raise ValueError("Selected tab does not exist")
    rows = table["rows"]
    if mapping.header_row > len(rows):
        raise ValueError("Header row is outside the sheet")
    indices = {key: column_index_from_string(col) - 1 for key, col in mapping.columns.items()}
    status_indices = {key: column_index_from_string(col) - 1 for key, col in mapping.status_columns.items()}
    all_indices = [*indices.values(), *status_indices.values()]
    if any(index >= MAX_COLUMNS for index in all_indices):
        raise ValueError("Mapped column is outside A:AF")
    if any(index >= len(rows[mapping.header_row - 1]) for index in all_indices):
        raise ValueError("A mapped column is missing from the header row")
    records, errors, warnings, seen, positions = [], [], [], set(), set()
    for row_number, row in enumerate(rows[mapping.header_row:], mapping.header_row + 1):
        if not any(cell.get("value") is not None or cell.get("formula") for cell in row):
            continue
        record, cells, invalid = {}, {}, False
        for key, index in indices.items():
            cell = row[index] if index < len(row) else {"value": None}
            location = f"'{mapping.sheet}'!{get_column_letter(index + 1)}{row_number}"
            value, formula = cell.get("value"), cell.get("formula")
            cells[key] = {"cell": location, "original": value, "formula": formula,
                          "provenance": "derived" if formula else mapping.evidence_kind}
            try:
                if key in METRICS:
                    status = mapping.measurement_statuses.get(key, "unknown")
                    if key in status_indices:
                        status_index = status_indices[key]
                        status_cell = row[status_index] if status_index < len(row) else {"value": None}
                        status_location = f"'{mapping.sheet}'!{get_column_letter(status_index + 1)}{row_number}"
                        raw_status = status_cell.get("value")
                        cells[key].update(status_cell=status_location, status_original=raw_status)
                        if status_cell.get("error") or status_cell.get("formula"):
                            errors.append({"cell": status_location, "field": key, "reason": "Use a literal measurement status, not a formula or error"})
                            invalid = True
                        elif raw_status is not None and str(raw_status).strip():
                            status = str(raw_status).strip().lower()
                            if status not in MEASUREMENT_STATUSES:
                                errors.append({"cell": status_location, "field": key, "reason": "Use measured, estimated, interpolated, calculated or unknown"})
                                invalid = True
                    cells[key]["measurement_status"] = "calculated" if formula else status
                if cell.get("error"):
                    raise ValueError("Spreadsheet error cell")
                if formula:
                    if value is None:
                        raise ValueError("Formula has no cached result; recalculate and save the workbook")
                    if not mapping.acknowledge_cached_formulas:
                        raise ValueError("Formula results require explicit cached-value acknowledgement")
                    warnings.append({"cell": location, "reason": "Using cached formula value; freshness is not independently verified"})
                if value is None or value == "":
                    if key in {"cycle_id", "doc"}:
                        raise ValueError("Required value is blank")
                    record[key] = None
                elif key == "doc" or key in METRICS:
                    parsed = number(value, mapping.decimal_separator) * mapping.scales.get(key, 1)
                    if not math.isfinite(parsed) or (parsed < 0 and key != "temperature_c"):
                        raise ValueError("Invalid measurement range")
                    if key == "doc" and (parsed < 1 or parsed != int(parsed)):
                        raise ValueError("Day of culture must be a positive integer")
                    if key == "survival_rate" and parsed > 100:
                        raise ValueError("Survival must be between 0 and 100 percent")
                    record[key] = int(parsed) if key == "doc" else parsed
                elif key == "observed_at":
                    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=ZoneInfo(mapping.timezone))
                    record[key] = parsed.isoformat()
                else:
                    record[key] = str(value).strip()
                    if not record[key]:
                        raise ValueError("Identifier cannot be whitespace")
            except (ValueError, TypeError, OverflowError) as exc:
                invalid = True
                errors.append({"cell": location, "field": key, "reason": str(exc)})
        if invalid:
            continue
        identity = record.get("record_id") or f"{record['cycle_id']}:{record['doc']}"
        position = (record["cycle_id"], record["doc"])
        if identity in seen or position in positions:
            errors.append({"cell": f"'{mapping.sheet}'!{row_number}", "reason": "Duplicate record identity or cycle/day"})
            continue
        seen.add(identity)
        positions.add(position)
        records.append({**record, "record_id": identity, "cells": cells})
    if not records:
        errors.append({"cell": mapping.sheet, "reason": "No valid observation rows"})
    return {"records": records, "errors": errors, "warnings": warnings,
            "accepted_rows": len(records), "blocked": bool(errors)}
