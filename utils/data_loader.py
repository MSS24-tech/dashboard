import io
import json
import re

import pandas as pd
import streamlit as st
from pdfminer.pdfparser import PDFSyntaxError
from python_calamine import CalamineError
from zipfile import BadZipFile


SALES_COLUMN_ALIASES = {
    "Date": (
        "date",
        "orderdate",
        "transactiondate",
        "invoicedate",
        "purchasedate",
        "salesdate",
        "createdat",
        "datetime",
        "timestamp",
    ),
    "Order ID": (
        "orderid",
        "ordernumber",
        "transactionid",
        "invoiceid",
        "billno",
    ),
    "Product": ("product", "productname", "item", "itemname", "sku"),
    "Category": ("category", "productcategory", "itemcategory", "producttype"),
    "Region": ("region", "city", "state", "market", "location"),
    "Quantity": ("quantity", "qty", "units", "unitssold"),
    "Sales": (
        "sales",
        "revenue",
        "totalrevenue",
        "amount",
        "totalamount",
        "totalsales",
        "netsales",
        "grosssales",
    ),
    "Cost": ("cost", "cogs", "costofgoods", "totalcost"),
    "Profit": ("profit", "grossprofit", "netprofit", "earnings"),
    "Customer": ("customer", "customername", "client", "buyer", "customerid"),
}
SALES_REQUIRED_COLUMNS = {
    "Date",
    "Product",
    "Category",
    "Region",
    "Quantity",
    "Sales",
    "Profit",
    "Customer",
}


class UploadDataError(ValueError):
    """A supported upload could not be read as tabular data."""


def _unique_column_names(columns: list[object]) -> list[str]:
    unique_names = []
    used_names = set()
    for index, value in enumerate(columns, start=1):
        name = str(value).strip() if value is not None else ""
        if not name:
            name = f"Column {index}"
        candidate = name
        suffix = 2
        while candidate in used_names:
            candidate = f"{name}_{suffix}"
            suffix += 1
        unique_names.append(candidate)
        used_names.add(candidate)
    return unique_names


@st.cache_data(show_spinner=False)
def get_excel_sheets(file_bytes: bytes) -> list[str]:
    try:
        with pd.ExcelFile(io.BytesIO(file_bytes), engine="calamine") as workbook:
            return workbook.sheet_names
    except (ValueError, BadZipFile, CalamineError) as error:
        raise UploadDataError(str(error)) from error


def _read_pdf_tables(file_bytes: bytes) -> pd.DataFrame:
    import pdfplumber

    tables = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as document:
        for page in document.pages:
            for table in page.extract_tables():
                if len(table) < 2:
                    continue
                headers = _unique_column_names(table[0])
                rows = []
                for row in table[1:]:
                    if not row or not any(value is not None for value in row):
                        continue
                    padded_row = list(row[: len(headers)])
                    padded_row.extend([None] * (len(headers) - len(padded_row)))
                    rows.append(padded_row)
                if rows:
                    tables.append(pd.DataFrame(rows, columns=headers))

    if not tables:
        raise ValueError(
            "No tables could be extracted from this PDF. "
            "Scanned PDFs need OCR before upload."
        )
    return pd.concat(tables, ignore_index=True)


def _read_docx_tables(file_bytes: bytes) -> pd.DataFrame:
    from docx import Document

    document = Document(io.BytesIO(file_bytes))
    tables = []
    for table in document.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        if len(rows) < 2:
            continue
        tables.append(pd.DataFrame(rows[1:], columns=_unique_column_names(rows[0])))

    if not tables:
        raise ValueError(
            "No tables were found in this Word document. "
            "Add a header row to a table and upload it again."
        )
    return pd.concat(tables, ignore_index=True)


def _read_json_records(file_bytes: bytes) -> pd.DataFrame:
    content = json.loads(file_bytes.decode("utf-8-sig"))
    if isinstance(content, list):
        return pd.json_normalize(content)
    if isinstance(content, dict):
        for key in ("data", "records", "results", "rows", "items"):
            value = content.get(key)
            if isinstance(value, list):
                if key == "data" and isinstance(content.get("columns"), list):
                    return pd.DataFrame(value, columns=content["columns"])
                return pd.json_normalize(value)
        if content and all(isinstance(value, list) for value in content.values()):
            return pd.DataFrame(content)
        return pd.json_normalize(content)
    raise ValueError("JSON must contain an object, an array of records, or columns.")


def _read_uploaded_data(
    file_bytes: bytes,
    extension: str,
    sheet_name: str | None,
) -> pd.DataFrame:
    if extension == ".csv":
        return pd.read_csv(io.BytesIO(file_bytes))
    if extension in {".xlsx", ".xls"}:
        return pd.read_excel(
            io.BytesIO(file_bytes),
            sheet_name=sheet_name,
            engine="calamine",
        )
    if extension == ".json":
        return _read_json_records(file_bytes)
    if extension == ".pdf":
        return _read_pdf_tables(file_bytes)
    if extension == ".docx":
        return _read_docx_tables(file_bytes)
    raise ValueError(f"Unsupported file format: {extension}")


@st.cache_data(show_spinner=False)
def read_uploaded_data(
    file_bytes: bytes,
    extension: str,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    try:
        return _read_uploaded_data(file_bytes, extension, sheet_name)
    except (ValueError, UnicodeDecodeError, BadZipFile, PDFSyntaxError, CalamineError) as error:
        raise UploadDataError(str(error)) from error


def normalize_sales_columns(data: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    data = data.copy()
    data.columns = _unique_column_names(list(data.columns))
    normalized_columns = {
        re.sub(r"[^a-z0-9]", "", column.casefold()): column
        for column in data.columns
    }

    rename_columns = {}
    source_columns = {}
    for canonical, aliases in SALES_COLUMN_ALIASES.items():
        if canonical in data.columns:
            source_columns[canonical] = canonical
            continue
        for alias in aliases:
            source = normalized_columns.get(re.sub(r"[^a-z0-9]", "", alias.casefold()))
            if source and source not in rename_columns:
                rename_columns[source] = canonical
                source_columns[canonical] = source
                break

    data = data.rename(columns=rename_columns)
    for column in data.columns:
        if data[column].map(lambda value: isinstance(value, (dict, list))).any():
            data[column] = data[column].map(
                lambda value: json.dumps(value, ensure_ascii=False)
                if isinstance(value, (dict, list))
                else value
            )
        if column == "Date" or re.search(r"date|time", column, flags=re.IGNORECASE):
            parsed_dates = pd.to_datetime(data[column], errors="coerce")
            if parsed_dates.notna().any():
                data[column] = parsed_dates.dt.normalize()
                continue
        if column in {"Order ID", "Product", "Category", "Region", "Customer"}:
            continue
        if not pd.api.types.is_numeric_dtype(data[column]):
            non_empty = data[column].notna()
            candidate = (
                data[column]
                .astype("string")
                .str.replace(r"[₹$€£¥,\s]", "", regex=True)
                .str.replace(r"^\((.+)\)$", r"-\1", regex=True)
            )
            numeric_values = pd.to_numeric(candidate, errors="coerce")
            has_id_name = re.search(
                r"(^|[^a-z])(?:id|code|zip|postal|phone|account)([^a-z]|$)",
                column,
                flags=re.IGNORECASE,
            )
            valid_ratio = (
                numeric_values[non_empty].notna().mean()
                if non_empty.any()
                else 0
            )
            if not has_id_name and valid_ratio >= 0.8:
                data[column] = numeric_values
    for column in ("Quantity", "Sales", "Cost", "Profit"):
        if column in data.columns:
            data[column] = pd.to_numeric(data[column], errors="coerce")
    if "Profit" not in data.columns and {"Sales", "Cost"}.issubset(data.columns):
        data["Profit"] = data["Sales"] - data["Cost"]
    return data, source_columns
