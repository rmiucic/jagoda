import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

RSD_TO_EUR = 118

st.set_page_config(page_title="Project Cost Dashboard", layout="wide")
st.title("Project Cost Dashboard")

# ── File uploaders ──────────────────────────────────────────────────────────
st.sidebar.header("Upload Files")
fee_file = st.sidebar.file_uploader(
    "FeeCalculation Excel (.xlsx)", type=["xlsx"], key="fee"
)
clockify_file = st.sidebar.file_uploader(
    "Clockify Time Report (.xlsx)", type=["xlsx"], key="clock"
)

if not fee_file or not clockify_file:
    st.info("Upload both files in the sidebar to get started.")
    st.stop()


# ── Loaders ─────────────────────────────────────────────────────────────────
@st.cache_data
def load_rates(fee_bytes: bytes) -> pd.DataFrame:
    """Return DataFrame with columns: Team Member, Title, Hourly Rate EUR."""
    # roles tab: Team Member → Title
    roles = pd.read_excel(fee_bytes, sheet_name="roles")
    roles.columns = ["Team Member", "Title"]
    roles["Title"] = roles["Title"].str.strip()

    # FeeCalc tab: scan col 0 (role name) and col 2 (RSD rate)
    fee_raw = pd.read_excel(fee_bytes, sheet_name="FeeCalc", header=None)

    # Build role → first valid numeric RSD rate mapping.
    # Start from row 32 (Excel) = index 31 to skip salary/overhead rows above.
    # Strip whitespace from role names because FeeCalc has trailing spaces.
    role_rate: dict[str, float] = {}
    for i in range(31, len(fee_raw)):
        row = fee_raw.iloc[i]
        role = row.iloc[0]
        rate = row.iloc[2]
        if not isinstance(role, str):
            continue
        role = role.strip()
        if (
            isinstance(rate, (int, float))
            and pd.notna(rate)
            and role not in role_rate
        ):
            role_rate[role] = float(rate)

    roles["Hourly Rate EUR"] = (
        roles["Title"].map(role_rate) / RSD_TO_EUR
    )

    missing = roles[roles["Hourly Rate EUR"].isna()]["Title"].tolist()
    if missing:
        st.warning(f"No hourly rate found in FeeCalc for role(s): {missing}")

    return roles[["Team Member", "Title", "Hourly Rate EUR"]]


@st.cache_data
def load_clockify(clock_bytes: bytes) -> pd.DataFrame:
    df = pd.read_excel(clock_bytes, sheet_name="Detailed Report")
    df["Task"] = df["Task"].fillna("Unassigned").str.strip()
    df["Tags"] = df["Tags"].fillna("Untagged").str.strip()
    return df


# ── Load & merge ────────────────────────────────────────────────────────────
rates = load_rates(fee_file.read())
fee_file.seek(0)  # reset after read

clockify = load_clockify(clockify_file.read())
clockify_file.seek(0)

merged = clockify.merge(
    rates[["Team Member", "Hourly Rate EUR"]],
    left_on="User",
    right_on="Team Member",
    how="left",
)

unmatched = merged[merged["Hourly Rate EUR"].isna()]["User"].unique()
if len(unmatched):
    st.warning(
        f"Users in Clockify with no matching rate: **{', '.join(unmatched)}**. "
        "Check that their names match exactly in the roles tab."
    )

merged["Cost EUR"] = merged["Duration (decimal)"] * merged["Hourly Rate EUR"]

# ── KPI strip ───────────────────────────────────────────────────────────────
total_cost = merged["Cost EUR"].sum()
total_hours = merged["Duration (decimal)"].sum()
n_people = merged["User"].nunique()

k1, k2, k3 = st.columns(3)
k1.metric("Total Cost", f"€ {total_cost:,.2f}")
k2.metric("Total Hours", f"{total_hours:,.1f} h")
k3.metric("Team Members", n_people)

st.divider()


# ── Chart helpers ────────────────────────────────────────────────────────────
COLORS = px.colors.qualitative.Safe


def total_bar(df: pd.DataFrame, group_col: str, title: str) -> go.Figure:
    agg = (
        df.groupby(group_col)["Cost EUR"]
        .sum()
        .reset_index()
        .sort_values("Cost EUR", ascending=False)
    )
    fig = px.bar(
        agg,
        x=group_col,
        y="Cost EUR",
        title=title,
        text=agg["Cost EUR"].map(lambda v: f"€{v:,.0f}"),
        color=group_col,
        color_discrete_sequence=COLORS,
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        showlegend=False,
        yaxis_title="Cost (EUR)",
        xaxis_title="",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def stacked_bar(df: pd.DataFrame, group_col: str, title: str) -> go.Figure:
    agg = (
        df.groupby([group_col, "User"])["Cost EUR"]
        .sum()
        .reset_index()
    )
    # order x-axis by total cost descending
    order = (
        agg.groupby(group_col)["Cost EUR"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    fig = px.bar(
        agg,
        x=group_col,
        y="Cost EUR",
        color="User",
        title=title,
        barmode="stack",
        category_orders={group_col: order},
        color_discrete_sequence=COLORS,
    )
    fig.update_layout(
        yaxis_title="Cost (EUR)",
        xaxis_title="",
        plot_bgcolor="rgba(0,0,0,0)",
        legend_title="Team Member",
    )
    return fig


def summary_table(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    pivot = (
        df.groupby([group_col, "User"])["Cost EUR"]
        .sum()
        .unstack(fill_value=0)
    )
    pivot["Total"] = pivot.sum(axis=1)
    return pivot.sort_values("Total", ascending=False)


# ── Tabs ─────────────────────────────────────────────────────────────────────
tab_task, tab_tags, tab_person = st.tabs(["By Task", "By Tags", "By Person"])

with tab_task:
    st.subheader("Cost by Task")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            total_bar(merged, "Task", "Total Cost per Task"),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            stacked_bar(merged, "Task", "Cost per Task — by Person"),
            use_container_width=True,
        )
    st.dataframe(
        summary_table(merged, "Task").style.format("€{:.2f}"),
        use_container_width=True,
    )

with tab_tags:
    st.subheader("Cost by Tags")
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            total_bar(merged, "Tags", "Total Cost per Tag"),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            stacked_bar(merged, "Tags", "Cost per Tag — by Person"),
            use_container_width=True,
        )
    st.dataframe(
        summary_table(merged, "Tags").style.format("€{:.2f}"),
        use_container_width=True,
    )

with tab_person:
    st.subheader("Cost by Team Member")
    person_agg = (
        merged.groupby("User")
        .agg(
            Hours=("Duration (decimal)", "sum"),
            Cost_EUR=("Cost EUR", "sum"),
        )
        .rename(columns={"Cost_EUR": "Cost EUR"})
        .sort_values("Cost EUR", ascending=False)
        .reset_index()
    )
    person_agg["Rate EUR/h"] = (
        merged.groupby("User")["Hourly Rate EUR"].first().reindex(person_agg["User"]).values
    )

    c1, c2 = st.columns(2)
    with c1:
        fig_h = px.bar(
            person_agg,
            x="User",
            y="Hours",
            title="Hours per Person",
            text=person_agg["Hours"].map(lambda v: f"{v:.1f}h"),
            color="User",
            color_discrete_sequence=COLORS,
        )
        fig_h.update_traces(textposition="outside")
        fig_h.update_layout(showlegend=False, xaxis_title="", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_h, use_container_width=True)
    with c2:
        fig_c = px.bar(
            person_agg,
            x="User",
            y="Cost EUR",
            title="Cost per Person (EUR)",
            text=person_agg["Cost EUR"].map(lambda v: f"€{v:,.0f}"),
            color="User",
            color_discrete_sequence=COLORS,
        )
        fig_c.update_traces(textposition="outside")
        fig_c.update_layout(showlegend=False, xaxis_title="", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_c, use_container_width=True)

    st.dataframe(
        person_agg.set_index("User").style.format(
            {"Hours": "{:.1f}", "Cost EUR": "€{:.2f}", "Rate EUR/h": "€{:.2f}"}
        ),
        use_container_width=True,
    )
