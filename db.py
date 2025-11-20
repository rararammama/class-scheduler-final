from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from config import settings

# Create Base first
Base = declarative_base()

# SQLite-compatible engine creation
try:
    if "sqlite" in settings.DATABASE_URL:
        # SQLite configuration
        sync_engine = create_engine(
            settings.DATABASE_URL,
            connect_args={"check_same_thread": False},  # Required for SQLite with multiple threads
            poolclass=StaticPool,  # Required for SQLite
            echo=True  # This will show SQL queries in console (helpful for debugging)
        )
        print(f"✅ SQLite engine created for: {settings.DATABASE_URL}")
    else:
        # PostgreSQL configuration (backward compatibility)
        sync_engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            pool_recycle=300,
            echo=True
        )
        print(f"✅ PostgreSQL engine created for: {settings.DATABASE_URL}")
        
except Exception as e:
    print(f"❌ Database engine creation failed: {e}")
    raise

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

# Dependency for FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()