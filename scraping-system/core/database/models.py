from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, Boolean, JSON, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from config.settings import Settings

Base = declarative_base()
engine = create_engine(Settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

class ScrapingRun(Base):
    """Registro de ejecuciones de scraping"""
    __tablename__ = 'scraping_runs'
    
    id = Column(Integer, primary_key=True)
    client_name = Column(String(100), nullable=False, index=True)
    site = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False)  # pending, running, success, failed
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    products_found = Column(Integer, default=0)
    products_saved = Column(Integer, default=0)
    errors = Column(Text)
    config_snapshot = Column(JSON)
    
    products = relationship("Product", back_populates="run")

class Product(Base):
    """Productos scrapeados"""
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey('scraping_runs.id'), nullable=False)
    
    # Identificación
    external_id = Column(String(200), index=True)  # ID del producto en el sitio
    source = Column(String(100), nullable=False)
    url = Column(Text, nullable=False)
    
    # Datos principales
    name = Column(Text, nullable=False)
    brand = Column(String(200))
    category = Column(String(200))
    
    # Precio
    price = Column(Float, nullable=False)
    currency = Column(String(10), default='ARS')
    original_price = Column(Float)
    discount_percentage = Column(Float)
    
    # Stock y disponibilidad
    stock_status = Column(String(50))
    available = Column(Boolean, default=True)
    
    # Vendedor
    seller = Column(String(200))
    seller_reputation = Column(Float)
    
    # Reviews
    rating = Column(Float)
    review_count = Column(Integer)
    
    # Envío
    free_shipping = Column(Boolean, default=False)
    shipping_cost = Column(Float)
    
    # Metadatos
    scraped_at = Column(DateTime, default=datetime.utcnow, index=True)
    raw_data = Column(JSON)  # Datos crudos del scraping
    
    # Normalización
    normalized_name = Column(Text)
    product_hash = Column(String(64), index=True)  # Hash para deduplicación
    
    run = relationship("ScrapingRun", back_populates="products")
    
    __table_args__ = (
        Index('idx_product_lookup', 'source', 'external_id'),
        Index('idx_product_search', 'name', 'brand'),
        Index('idx_price_tracking', 'external_id', 'scraped_at'),
    )

class PriceHistory(Base):
    """Historial de precios para tracking"""
    __tablename__ = 'price_history'
    
    id = Column(Integer, primary_key=True)
    product_external_id = Column(String(200), nullable=False, index=True)
    source = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    available = Column(Boolean, default=True)
    recorded_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    __table_args__ = (
        Index('idx_price_tracking', 'product_external_id', 'recorded_at'),
    )

class Alert(Base):
    """Alertas generadas"""
    __tablename__ = 'alerts'
    
    id = Column(Integer, primary_key=True)
    client_name = Column(String(100), nullable=False)
    alert_type = Column(String(50), nullable=False)  # price_drop, new_product, stock_change
    product_id = Column(Integer, ForeignKey('products.id'))
    message = Column(Text)
    data = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    notified = Column(Boolean, default=False)
    notified_at = Column(DateTime)

# Crear tablas
Base.metadata.create_all(engine)