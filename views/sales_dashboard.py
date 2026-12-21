import pandas as pd
import plotly.express as px
import streamlit as st

from views.data_explorer import render_dynamic_explorer


def render_sales_dashboard(filtered_df: pd.DataFrame) -> None:
    revenue = filtered_df["Sales"].sum()
    profit = filtered_df["Profit"].sum()
    has_order_id = "Order ID" in filtered_df.columns
    transaction_count = (
        filtered_df["Order ID"].nunique() if has_order_id else len(filtered_df)
    )
    units = filtered_df["Quantity"].sum()
    margin = (profit / revenue * 100) if revenue else 0
    average_transaction_value = (
        revenue / transaction_count if transaction_count else 0
    )
    active_customers = filtered_df["Customer"].nunique()
    units_per_transaction = units / transaction_count if transaction_count else 0
    customer_group = filtered_df.groupby("Customer", dropna=False)
    customer_order_counts = (
        customer_group["Order ID"].nunique()
        if has_order_id
        else customer_group.size()
    )
    repeat_customers = int((customer_order_counts > 1).sum())
    repeat_customer_rate = (
        repeat_customers / active_customers * 100 if active_customers else 0
    )

    st.subheader("Business Overview")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Total Revenue", f"₹{revenue:,.0f}", border=True)
    c2.metric("Total Profit", f"₹{profit:,.0f}", border=True)
    c3.metric(
        "Total Orders" if has_order_id else "Transactions",
        f"{transaction_count:,}",
        border=True,
    )
    c4.metric("Active Customers", f"{active_customers:,}", border=True)
    c5.metric("Profit Margin", f"{margin:.1f}%", border=True)

    st.caption(
        f"{'Average Order Value' if has_order_id else 'Average Transaction Value'}: "
        f"₹{average_transaction_value:,.2f}"
    )
    st.caption(
        f"Units per {'order' if has_order_id else 'transaction'}: "
        f"{units_per_transaction:.2f} | "
        f"Repeat-customer rate: {repeat_customer_rate:.1f}% "
        f"({repeat_customers:,} customers)"
    )
    if not has_order_id:
        st.caption("Without an Order ID field, each row is counted as one transaction.")
    render_dynamic_explorer(filtered_df)

    st.subheader("Sales performance", icon=":material/trending_up:")

    filtered_df["Month"] = filtered_df["Date"].dt.to_period("M").astype(str)
    monthly = (
        filtered_df.groupby("Month", as_index=False)
        .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"))
    )

    col1, col2 = st.columns(2)

    with col1:
        fig = px.line(
            monthly,
            x="Month",
            y="Sales",
            markers=True,
            title="Monthly Revenue Trend",
            labels={"Sales": "Revenue (₹)", "Month": "Month"},
        )
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Monthly revenue trend showing sales totals over the selected period",
        )

    with col2:
        fig = px.bar(
            monthly,
            x="Month",
            y="Profit",
            title="Monthly Profit",
            color="Profit",
            labels={"Profit": "Profit (₹)"},
        )
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Monthly profit totals over the selected period",
        )

    st.subheader(
        "Category & product analysis",
        icon=":material/category:",
    )

    col1, col2 = st.columns(2)
    category_sales = (
        filtered_df.groupby("Category", as_index=False)["Sales"].sum()
    )

    with col1:
        fig = px.pie(
            category_sales,
            names="Category",
            values="Sales",
            hole=0.45,
            title="Revenue by Category",
        )
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Revenue share by category",
        )

    product_sales = (
        filtered_df.groupby("Product", as_index=False)["Sales"]
        .sum()
        .sort_values("Sales", ascending=False)
    )

    with col2:
        fig = px.bar(
            product_sales,
            x="Sales",
            y="Product",
            orientation="h",
            title="Product Revenue Ranking",
            color="Sales",
        )
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Products ranked from highest to lowest revenue",
        )

    st.subheader("Regional performance", icon=":material/public:")

    region_sales = (
        filtered_df.groupby("Region", as_index=False)
        .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"))
    )
    fig = px.bar(
        region_sales,
        x="Region",
        y="Sales",
        color="Region",
        title="Revenue by Region",
    )
    st.plotly_chart(
        fig,
        width="stretch",
        alt="Revenue totals by region",
    )

    st.subheader("Profitability analysis", icon=":material/account_tree:")

    category_profitability = (
        filtered_df.groupby("Category", as_index=False)
        .agg(
            Revenue=("Sales", "sum"),
            Profit=("Profit", "sum"),
            Units=("Quantity", "sum"),
        )
    )
    category_profitability["Profit Margin"] = (
        category_profitability["Profit"]
        / category_profitability["Revenue"].replace(0, pd.NA)
        * 100
    ).fillna(0)
    category_profitability = category_profitability.sort_values(
        "Profit",
        ascending=False,
    )

    region_count_column = "Orders" if has_order_id else "Transactions"
    region_aggregation = {
        "Revenue": ("Sales", "sum"),
        "Profit": ("Profit", "sum"),
        region_count_column: (
            ("Order ID", "nunique")
            if has_order_id
            else ("Region", "size")
        ),
    }
    region_profitability = filtered_df.groupby("Region", as_index=False).agg(
        **region_aggregation
    )
    region_profitability["Profit Margin"] = (
        region_profitability["Profit"]
        / region_profitability["Revenue"].replace(0, pd.NA)
        * 100
    ).fillna(0)

    p1, p2 = st.columns(2)

    with p1:
        st.markdown("**Category profitability**")
        st.dataframe(
            category_profitability,
            width="stretch",
            hide_index=True,
            alt="Revenue, profit, units, and profit margin by category",
            column_config={
                "Revenue": st.column_config.NumberColumn(
                    "Revenue",
                    format="₹%.2f",
                ),
                "Profit": st.column_config.NumberColumn(
                    "Profit",
                    format="₹%.2f",
                ),
                "Units": st.column_config.NumberColumn(
                    "Units",
                    format="%,d",
                ),
                "Profit Margin": st.column_config.ProgressColumn(
                    "Profit Margin",
                    format="%.1f%%",
                    min_value=0,
                    max_value=max(
                        100.0,
                        float(category_profitability["Profit Margin"].max()),
                    ),
                ),
            },
        )

    with p2:
        st.markdown("**Regional profitability**")
        st.dataframe(
            region_profitability.sort_values("Profit", ascending=False),
            width="stretch",
            hide_index=True,
            alt=(
                "Revenue, profit, "
                f"{region_count_column.lower()}, and profit margin by region"
            ),
            column_config={
                "Revenue": st.column_config.NumberColumn(
                    "Revenue",
                    format="₹%.2f",
                ),
                "Profit": st.column_config.NumberColumn(
                    "Profit",
                    format="₹%.2f",
                ),
                region_count_column: st.column_config.NumberColumn(
                    region_count_column,
                    format="%,d",
                ),
                "Profit Margin": st.column_config.ProgressColumn(
                    "Profit Margin",
                    format="%.1f%%",
                    min_value=0,
                    max_value=max(
                        100.0,
                        float(region_profitability["Profit Margin"].max()),
                    ),
                ),
            },
        )

    st.subheader("Customer value", icon=":material/person:")

    customer_count_column = "Orders" if has_order_id else "Transactions"
    average_value_column = (
        "Average Order Value" if has_order_id else "Average Transaction Value"
    )
    customer_aggregation = {
        "Revenue": ("Sales", "sum"),
        "Profit": ("Profit", "sum"),
        customer_count_column: (
            ("Order ID", "nunique")
            if has_order_id
            else ("Customer", "size")
        ),
        "Units": ("Quantity", "sum"),
    }
    customer_summary = filtered_df.groupby("Customer", as_index=False).agg(
        **customer_aggregation
    )
    customer_summary[average_value_column] = (
        customer_summary["Revenue"]
        / customer_summary[customer_count_column].replace(0, pd.NA)
    ).fillna(0)
    customer_summary["Profit Margin"] = (
        customer_summary["Profit"]
        / customer_summary["Revenue"].replace(0, pd.NA)
        * 100
    ).fillna(0)
    top_customers = customer_summary.sort_values(
        "Revenue",
        ascending=False,
    ).head(10)

    st.dataframe(
        top_customers,
        width="stretch",
        hide_index=True,
        alt="Top 10 customers ranked by revenue",
        column_config={
            "Revenue": st.column_config.NumberColumn("Revenue", format="₹%.2f"),
            "Profit": st.column_config.NumberColumn("Profit", format="₹%.2f"),
            customer_count_column: st.column_config.NumberColumn(
                customer_count_column,
                format="%,d",
            ),
            "Units": st.column_config.NumberColumn("Units", format="%,d"),
            average_value_column: st.column_config.NumberColumn(
                average_value_column,
                format="₹%.2f",
            ),
            "Profit Margin": st.column_config.NumberColumn(
                "Profit Margin",
                format="%.1f%%",
            ),
        },
    )

    st.subheader("Business insights", icon=":material/lightbulb:")

    best_product = product_sales.iloc[0]["Product"]
    best_category = category_sales.sort_values(
        "Sales",
        ascending=False,
    ).iloc[0]["Category"]
    best_region = region_sales.sort_values(
        "Sales",
        ascending=False,
    ).iloc[0]["Region"]
    best_margin_category = category_profitability.sort_values(
        "Profit Margin",
        ascending=False,
    ).iloc[0]["Category"]
    top_customer = top_customers.iloc[0]["Customer"]
    top_customer_share = (
        top_customers["Revenue"].sum() / revenue * 100 if revenue else 0
    )

    i1, i2, i3, i4, i5 = st.columns(5)

    i1.info(f"Top product\n\n{best_product}")
    i2.success(f"Leading category\n\n{best_category}")
    i3.warning(f"Best region\n\n{best_region}")
    i4.info(f"Best margin category\n\n{best_margin_category}")
    i5.success(f"Top customer\n\n{top_customer}")

    st.caption(
        f"The top 10 customers contribute {top_customer_share:.1f}% "
        "of revenue in the selected period."
    )

    st.subheader("Sales transaction details", icon=":material/table:")
    st.dataframe(
        filtered_df.sort_values("Date", ascending=False),
        width="stretch",
        hide_index=True,
        alt="Sales transactions for the selected date range, categories, and regions",
        column_config={
            "Date": st.column_config.DateColumn(
                "Date",
                format="YYYY-MM-DD",
            )
        },
    )

    csv = filtered_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download sales report",
        icon=":material/download:",
        data=csv,
        file_name="retail_sales_report.csv",
        mime="text/csv",
        width="stretch",
    )

    st.caption("Retail Sales Analytics | Built with Python, Pandas and Streamlit")
