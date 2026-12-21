import hashlib

import streamlit as st

from utils.data_loader import (
    SALES_REQUIRED_COLUMNS,
    UploadDataError,
    get_excel_sheets,
    normalize_sales_columns,
    read_uploaded_data,
)
from views.data_explorer import render_dynamic_explorer
from views.sales_dashboard import render_sales_dashboard


st.set_page_config(
    page_title="Retail Sales Analytics",
    page_icon=":material/analytics:",
    layout="wide",
)

st.title(
    "Retail Sales Analytics",
    icon=":material/analytics:",
    anchor=False,
)
st.caption("Business intelligence and sales performance dashboard")

st.sidebar.header("Data source")
uploaded_file = st.sidebar.file_uploader(
    "Upload a data document",
    type=["csv", "xlsx", "xls", "json", "pdf", "docx"],
    help="Supported formats: CSV, Excel, JSON, PDF tables, and Word tables.",
)

if not uploaded_file:
    st.info(
        "Upload a data document to populate the dashboard.",
        icon=":material/upload_file:",
    )
    st.stop()

extension = "." + uploaded_file.name.rsplit(".", 1)[-1].casefold()
file_bytes = uploaded_file.getvalue()
selected_sheet = None

try:
    if extension in {".xlsx", ".xls"}:
        sheets = get_excel_sheets(file_bytes)
        if not sheets:
            st.error("The Excel document contains no worksheets.")
            st.stop()
        if len(sheets) > 1:
            selected_sheet = st.sidebar.selectbox(
                "Select worksheet",
                sheets,
                key=f"excel_sheet_{hashlib.sha256(file_bytes).hexdigest()[:12]}",
            )
        else:
            selected_sheet = sheets[0]
    df = read_uploaded_data(file_bytes, extension, selected_sheet)
except UploadDataError as error:
    st.error(f"Could not read this document: {error}")
    st.stop()

if df.empty:
    st.error("The selected document contains no tabular data.")
    st.stop()

df, mapped_columns = normalize_sales_columns(df)
mappings = [
    f"{source} → {target}"
    for target, source in mapped_columns.items()
    if source != target
]
if mappings:
    st.caption("Recognized sales fields: " + ", ".join(mappings))

if "Date" in df.columns:
    df = df.dropna(subset=["Date"])
if "Sales" in df.columns:
    df = df.dropna(subset=["Sales"])

if df.empty:
    st.error("No valid rows remain after parsing the document.")
    st.stop()

missing_sales_fields = SALES_REQUIRED_COLUMNS.difference(df.columns)
if missing_sales_fields:
    st.info(
        "This document does not contain all fields for the sales dashboard. "
        "Showing dynamic analysis for the available columns. "
        "Recognized sales fields: "
        + (", ".join(sorted(set(df.columns) & SALES_REQUIRED_COLUMNS)) or "none")
    )
    render_dynamic_explorer(df)
    st.subheader("Uploaded data", icon=":material/table:")
    st.dataframe(
        df,
        width="stretch",
        hide_index=True,
        alt="Tabular data extracted from the uploaded document",
    )
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download extracted data as CSV",
        data=csv,
        file_name="extracted_data.csv",
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
    )
    st.stop()

df = df.dropna(subset=["Quantity", "Sales", "Profit"])
if df.empty:
    st.error("No valid sales rows remain after parsing dates and numeric fields.")
    st.stop()

st.sidebar.divider()
st.sidebar.header("Dashboard filters")

min_date = df["Date"].min().date()
max_date = df["Date"].max().date()

date_range = st.sidebar.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
    format="YYYY-MM-DD",
)
categories = st.sidebar.multiselect(
    "Select categories",
    sorted(df["Category"].dropna().unique()),
    default=sorted(df["Category"].dropna().unique()),
)
regions = st.sidebar.multiselect(
    "Select regions",
    sorted(df["Region"].dropna().unique()),
    default=sorted(df["Region"].dropna().unique()),
)

if len(date_range) != 2:
    st.warning("Please select both a start date and end date.")
    st.stop()

start_date, end_date = date_range
filtered_df = df[
    (df["Date"].dt.date >= start_date)
    & (df["Date"].dt.date <= end_date)
    & (df["Category"].isin(categories))
    & (df["Region"].isin(regions))
].copy()

if filtered_df.empty:
    st.warning("No sales data found for the selected filters.")
    st.stop()

render_sales_dashboard(filtered_df)
