from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import pandas as pd

from core.database.models import SessionLocal, Product, PriceHistory, ScrapingRun, Alert
from workers.tasks import run_client_scraping
from core.datalake.storage_manager import DataLakeManager

app = FastAPI(
    title="Scraping + Pricing Intelligence API",
    description="B2B Industrial Scraping System",
    version="2.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ============================================================================
# Models
# ============================================================================

class ProductResponse(BaseModel):
    id: int
    external_id: Optional[str]
    name: str
    brand: Optional[str]
    price: float
    currency: str
    source: str
    url: str
    scraped_at: datetime
    
    class Config:
        from_attributes = True

class PriceHistoryResponse(BaseModel):
    recorded_at: datetime
    price: float
    available: bool

class ScrapingJobRequest(BaseModel):
    client_name: str
    async_mode: bool = True

class PricingAnalysisResponse(BaseModel):
    product_count: int
    avg_price: float
    min_price: float
    max_price: float
    price_trend: str  # up, down, stable
    volatility: float

# ============================================================================
# Endpoints - Products
# ============================================================================

@app.get("/api/products", response_model=List[ProductResponse])
def get_products(
    client_name: Optional[str] = None,
    source: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    db = Depends(get_db)
):
    """Get products with filters"""
    
    query = db.query(Product)
    
    if client_name:
        # Filter by client via run relationship
        query = query.join(ScrapingRun).filter(ScrapingRun.client_name == client_name)
    
    if source:
        query = query.filter(Product.source == source)
    
    if brand:
        query = query.filter(Product.brand.ilike(f"%{brand}%"))
    
    if min_price:
        query = query.filter(Product.price >= min_price)
    
    if max_price:
        query = query.filter(Product.price <= max_price)
    
    products = query.order_by(Product.scraped_at.desc()).offset(offset).limit(limit).all()
    
    return products

@app.get("/api/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db = Depends(get_db)):
    """Get single product"""
    
    product = db.query(Product).filter(Product.id == product_id).first()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return product

# ============================================================================
# Endpoints - Price History
# ============================================================================

@app.get("/api/products/{external_id}/history", response_model=List[PriceHistoryResponse])
def get_price_history(
    external_id: str,
    days: int = Query(30, le=365),
    db = Depends(get_db)
):
    """Get price history for a product"""
    
    since = datetime.now() - timedelta(days=days)
    
    history = db.query(PriceHistory)\
        .filter(PriceHistory.product_external_id == external_id)\
        .filter(PriceHistory.recorded_at >= since)\
        .order_by(PriceHistory.recorded_at.desc())\
        .all()
    
    return history

# ============================================================================
# Endpoints - Pricing Analysis
# ============================================================================

@app.get("/api/pricing/analysis", response_model=PricingAnalysisResponse)
def get_pricing_analysis(
    client_name: str,
    source: Optional[str] = None,
    days: int = Query(7, le=90),
    db = Depends(get_db)
):
    """Get pricing analysis and trends"""
    
    since = datetime.now() - timedelta(days=days)
    
    query = db.query(Product)\
        .join(ScrapingRun)\
        .filter(ScrapingRun.client_name == client_name)\
        .filter(Product.scraped_at >= since)
    
    if source:
        query = query.filter(Product.source == source)
    
    products = query.all()
    
    if not products:
        raise HTTPException(status_code=404, detail="No products found")
    
    prices = [p.price for p in products]
    
    # Calculate trend
    df = pd.DataFrame([{'date': p.scraped_at.date(), 'price': p.price} for p in products])
    daily_avg = df.groupby('date')['price'].mean().sort_index()
    
    if len(daily_avg) > 1:
        recent_avg = daily_avg.tail(3).mean()
        older_avg = daily_avg.head(3).mean()
        
        if recent_avg > older_avg * 1.05:
            trend = "up"
        elif recent_avg < older_avg * 0.95:
            trend = "down"
        else:
            trend = "stable"
    else:
        trend = "stable"
    
    # Volatility (coefficient of variation)
    import numpy as np
    volatility = np.std(prices) / np.mean(prices) if prices else 0
    
    return {
        'product_count': len(products),
        'avg_price': np.mean(prices),
        'min_price': min(prices),
        'max_price': max(prices),
        'price_trend': trend,
        'volatility': round(volatility, 4)
    }

# ============================================================================
# Endpoints - Scraping Jobs
# ============================================================================

@app.post("/api/scraping/run")
def run_scraping(job: ScrapingJobRequest, background_tasks: BackgroundTasks):
    """Trigger scraping job"""
    
    if job.async_mode:
        # Run with Celery
        task = run_client_scraping.delay(job.client_name)
        
        return {
            'status': 'queued',
            'task_id': task.id,
            'client': job.client_name
        }
    else:
        # Run in background thread
        from core.pipeline.industrial_pipeline import IndustrialPipeline
        from config.settings import Settings
        
        def run_sync():
            config = Settings.load_client_config(job.client_name)
            pipeline = IndustrialPipeline(config)
            pipeline.run()
        
        background_tasks.add_task(run_sync)
        
        return {
            'status': 'running',
            'client': job.client_name
        }

@app.get("/api/scraping/status/{task_id}")
def get_task_status(task_id: str):
    """Get scraping task status"""
    
    from celery.result import AsyncResult
    
    task = AsyncResult(task_id)
    
    return {
        'task_id': task_id,
        'status': task.status,
        'result': task.result if task.ready() else None
    }

@app.get("/api/scraping/runs")
def get_scraping_runs(
    client_name: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    db = Depends(get_db)
):
    """Get scraping run history"""
    
    query = db.query(ScrapingRun)
    
    if client_name:
        query = query.filter(ScrapingRun.client_name == client_name)
    
    if status:
        query = query.filter(ScrapingRun.status == status)
    
    runs = query.order_by(ScrapingRun.started_at.desc()).limit(limit).all()
    
    return [
        {
            'id': r.id,
            'client_name': r.client_name,
            'site': r.site,
            'status': r.status,
            'products_found': r.products_found,
            'started_at': r.started_at,
            'completed_at': r.completed_at,
            'errors': r.errors
        }
        for r in runs
    ]

# ============================================================================
# Endpoints - Alerts
# ============================================================================

@app.get("/api/alerts")
def get_alerts(
    client_name: Optional[str] = None,
    alert_type: Optional[str] = None,
    notified: Optional[bool] = None,
    limit: int = 100,
    db = Depends(get_db)
):
    """Get alerts"""
    
    query = db.query(Alert)
    
    if client_name:
        query = query.filter(Alert.client_name == client_name)
    
    if alert_type:
        query = query.filter(Alert.alert_type == alert_type)
    
    if notified is not None:
        query = query.filter(Alert.notified == notified)
    
    alerts = query.order_by(Alert.created_at.desc()).limit(limit).all()
    
    return [
        {
            'id': a.id,
            'client_name': a.client_name,
            'alert_type': a.alert_type,
            'message': a.message,
            'data': a.data,
            'created_at': a.created_at,
            'notified': a.notified
        }
        for a in alerts
    ]

# ============================================================================
# Endpoints - Export
# ============================================================================

@app.get("/api/export/csv")
def export_csv(
    client_name: str,
    source: Optional[str] = None,
    days: int = 7
):
    """Export data to CSV"""
    
    from fastapi.responses import StreamingResponse
    import io
    
    datalake = DataLakeManager(client_name, source or 'all')
    df = datalake.get_historical_data(days=days)
    
    if df.empty:
        raise HTTPException(status_code=404, detail="No data found")
    
    # Create CSV
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    stream.seek(0)
    
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={client_name}_{datetime.now().strftime('%Y%m%d')}.csv"
        }
    )

# ============================================================================
# Endpoints - Webhooks
# ============================================================================

@app.post("/api/webhooks/register")
def register_webhook(webhook: Dict[str, Any]):
    """Register webhook for notifications"""
    
    # Store in database or config
    # This is a placeholder
    
    return {
        'status': 'registered',
        'webhook_id': 'webhook_123',
        'url': webhook['url']
    }

# ============================================================================
# Health & Metrics
# ============================================================================

@app.get("/health")
def health_check():
    """Health check endpoint"""
    
    return {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '2.0.0'
    }

@app.get("/api/metrics")
def get_metrics(db = Depends(get_db)):
    """System metrics"""
    
    total_products = db.query(Product).count()
    total_runs = db.query(ScrapingRun).count()
    
    recent_runs = db.query(ScrapingRun)\
        .filter(ScrapingRun.started_at >= datetime.now() - timedelta(days=7))\
        .count()
    
    success_runs = db.query(ScrapingRun)\
        .filter(ScrapingRun.status == 'success')\
        .filter(ScrapingRun.started_at >= datetime.now() - timedelta(days=7))\
        .count()
    
    success_rate = (success_runs / recent_runs * 100) if recent_runs > 0 else 0
    
    return {
        'total_products': total_products,
        'total_runs': total_runs,
        'recent_runs_7d': recent_runs,
        'success_rate_7d': round(success_rate, 2),
        'active_alerts': db.query(Alert).filter(Alert.notified == False).count()
    }