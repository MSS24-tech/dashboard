import pandas as pd
import plotly.express as px
import streamlit as st


def render_dynamic_explorer(data: pd.DataFrame) -> None:
    st.subheader("Explore uploaded data", icon=":material/query_stats:")

    datetime_columns = [
        column
        for column in data.columns
        if pd.api.types.is_datetime64_any_dtype(data[column])
    ]
    numeric_columns = data.select_dtypes(include="number").columns.tolist()
    dimension_columns = [
        column
        for column in data.columns
        if column not in numeric_columns and column != "Order ID"
    ]

    row_metric, field_metric, numeric_metric, date_metric = st.columns(4)
    row_metric.metric("Rows", f"{len(data):,}", border=True)
    field_metric.metric("Fields", f"{len(data.columns):,}", border=True)
    numeric_metric.metric("Numeric fields", f"{len(numeric_columns):,}", border=True)
    date_metric.metric("Date fields", f"{len(datetime_columns):,}", border=True)

    if numeric_columns and dimension_columns:
        dimension, measure, aggregation = st.columns(3)
        with dimension:
            selected_dimension = st.selectbox(
                "Break down by",
                dimension_columns,
                key="explore_dimension",
            )
        with measure:
            selected_measure = st.selectbox(
                "Measure",
                numeric_columns,
                key="explore_measure",
            )
        with aggregation:
            selected_aggregation = st.selectbox(
                "Aggregation",
                ["Sum", "Average"],
                key="explore_aggregation",
            )

        grouped = data.groupby(selected_dimension, dropna=False)[selected_measure]
        summary = (
            grouped.sum(min_count=1)
            if selected_aggregation == "Sum"
            else grouped.mean()
        ).reset_index()
        if selected_dimension in datetime_columns:
            summary = summary.sort_values(selected_dimension)
            chart = px.line(
                summary,
                x=selected_dimension,
                y=selected_measure,
                markers=True,
                title=f"{selected_aggregation} {selected_measure} over {selected_dimension}",
            )
        else:
            summary = summary.sort_values(
                selected_measure,
                ascending=False,
            ).head(30)
            chart = px.bar(
                summary,
                x=selected_dimension,
                y=selected_measure,
                title=f"{selected_aggregation} {selected_measure} by {selected_dimension}",
            )
        st.plotly_chart(
            chart,
            width="stretch",
            alt=f"{selected_aggregation} {selected_measure} grouped by {selected_dimension}",
        )
    elif numeric_columns:
        st.info("Add a categorical or date field to the document to chart measures.")
    else:
        st.info("No numeric fields were detected for measure-based analysis.")

    if numeric_columns:
        st.markdown("**Numeric summary**")
        st.dataframe(
            data[numeric_columns].describe().transpose(),
            width="stretch",
            alt="Descriptive statistics for numeric fields in the uploaded document",
        )
