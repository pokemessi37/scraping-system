import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import requests

# Config
st.set_page_config(
    page_title="Scraping + Pricing Intelligence",
    page_icon="📊",
    layout="wide"
)

API_BASE = "http://localhost:8000/api"

# ============================================================================
# Sidebar
# ============================================================================

st.sidebar.title("🔍 Scraping Intelligence")

page = st.sidebar.selectbox(
    "Navigation",
    ["Dashboard", "Products", "Price History", "Alerts", "Scraping Jobs"]
)

client_name = st.sidebar.text_input("Client Name", "cliente_zapatos")

# ============================================================================
# Page: Dashboard
# ============================================================================

if page == "Dashboard":
    st.title("📊 Pricing Intelligence Dashboard")
    
    # Metrics
    metrics_data = requests.get(f"{API_BASE}/metrics").json()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Products", f"{metrics_data['total_products']:,}")
    
    with col2:
        st.metric("Success Rate", f"{metrics_data['success_rate_7d']:.1f}%")
    
    with col3:
        st.metric("Recent Runs (7d)", metrics_data['recent_runs_7d'])
    
    with col4:
        st.metric("Active Alerts", metrics_data['active_alerts'])
    
    st.divider()
    
    # Pricing Analysis
    st.subheader("💰 Pricing Analysis")
    
    days = st.slider("Days", 7, 90, 30)
    
    pricing_data = requests.get(
        f"{API_BASE}/pricing/analysis",
        params={'client_name': client_name, 'days': days}
    ).json()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Average Price", f"${pricing_data['avg_price']:,.2f}")
    
    with col2:
        st.metric("Price Range", 
                 f"${pricing_data['min_price']:,.0f} - ${pricing_data['max_price']:,.0f}")
    
    with col3:
        trend_icon = "📈" if pricing_data['price_trend'] == 'up' else "📉" if pricing_data['price_trend'] == 'down' else "➡️"
        st.metric("Trend", f"{trend_icon} {pricing_data['price_trend']}")
    
    # Product Count
    st.metric("Products Analyzed", f"{pricing_data['product_count']:,}")
    
    st.divider()
    
    # Recent Runs
    st.subheader("🔄 Recent Scraping Runs")
    
    runs_data = requests.get(
        f"{API_BASE}/scraping/runs",
        params={'client_name': client_name, 'limit': 10}
    ).json()
    
    df_runs = pd.DataFrame(runs_data)
    
    if not df_runs.empty:
        df_runs['started_at'] = pd.to_datetime(df_runs['started_at'])
        st.dataframe(
            df_runs[['site', 'status', 'products_found', 'started_at']],
            use_container_width=True
        )

# ============================================================================
# Page: Products
# ============================================================================

elif page == "Products":
    st.title("🛍️ Products")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        source = st.selectbox("Source", ["All", "mercadolibre", "amazon"])
    
    with col2:
        brand = st.text_input("Brand")
    
    with col3:
        limit = st.number_input("Limit", 10, 1000, 100)
    
    # Fetch products
    params = {'client_name': client_name, 'limit': limit}
    
    if source != "All":
        params['source'] = source
    
    if brand:
        params['brand'] = brand
    
    products_data = requests.get(f"{API_BASE}/products", params=params).json()
    
    df_products = pd.DataFrame(products_data)
    
    if not df_products.empty:
        st.write(f"Found {len(df_products)} products")
        
        # Price distribution
        fig = px.histogram(
            df_products,
            x='price',
            nbins=50,
            title='Price Distribution'
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Products table
        st.dataframe(
            df_products[['name', 'brand', 'price', 'source', 'scraped_at']],
            use_container_width=True
        )

# ============================================================================
# Page: Price History
# ============================================================================

elif page == "Price History":
    st.title("📈 Price History & Trends")
    
    external_id = st.text_input("Product External ID", "MLA-123456789")
    days = st.slider("Days", 7, 365, 30)
    
    if st.button("Load History"):
        history_data = requests.get(
            f"{API_BASE}/products/{external_id}/history",
            params={'days': days}
        ).json()
        
        if history_data:
            df_history = pd.DataFrame(history_data)
            df_history['recorded_at'] = pd.to_datetime(df_history['recorded_at'])
            
            # Price trend chart
            fig = go.Figure()
            
            fig.add_trace(go.Scatter(
                x=df_history['recorded_at'],
                y=df_history['price'],
                mode='lines+markers',
                name='Price'
            ))
            
            fig.update_layout(
                title=f'Price Trend - {external_id}',
                xaxis_title='Date',
                yaxis_title='Price ($)',
                hovermode='x unified'
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Stats
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Min Price", f"${df_history['price'].min():,.2f}")
            
            with col2:
                st.metric("Max Price", f"${df_history['price'].max():,.2f}")
            
            with col3:
                st.metric("Avg Price", f"${df_history['price'].mean():,.2f}")

# ============================================================================
# Page: Alerts
# ============================================================================

elif page == "Alerts":
    st.title("🔔 Alerts & Notifications")
    
    alert_type_filter = st.selectbox(
        "Alert Type",
        ["All", "price_drop", "new_product", "low_stock", "scraping_error"]
    )
    
    params = {'client_name': client_name}
    
    if alert_type_filter != "All":
        params['alert_type'] = alert_type_filter
    
    alerts_data = requests.get(f"{API_BASE}/alerts", params=params).json()
    
    df_alerts = pd.DataFrame(alerts_data)
    
    if not df_alerts.empty:
        df_alerts['created_at'] = pd.to_datetime(df_alerts['created_at'])
        
        # Unread alerts
        unread = df_alerts[df_alerts['notified'] == False]
        st.info(f"{len(unread)} unread alerts")
        
        # Display alerts
        for _, alert in df_alerts.iterrows():
            icon = "🔴" if not alert['notified'] else "✅"
            
            with st.expander(f"{icon} {alert['alert_type']} - {alert['created_at'].strftime('%Y-%m-%d %H:%M')}"):
                st.write(alert['message'])
                st.json(alert['data'])

# ============================================================================
# Page: Scraping Jobs
# ============================================================================

elif page == "Scraping Jobs":
    st.title("⚙️ Scraping Jobs")
    
    if st.button("🚀 Run Scraping Now"):
        response = requests.post(
            f"{API_BASE}/scraping/run",
            json={'client_name': client_name, 'async_mode': True}
        )
        
        if response.status_code == 200:
            st.success(f"Job queued: {response.json()['task_id']}")
    
    st.divider()
    
    # Job history
    runs_data = requests.get(
        f"{API_BASE}/scraping/runs",
        params={'client_name': client_name}
    ).json()
    
    df_runs = pd.DataFrame(runs_data)
    
    if not df_runs.empty:
        df_runs['started_at'] = pd.to_datetime(df_runs['started_at'])
        
        st.dataframe(df_runs, use_container_width=True)