# filename: config.py
import os
import secrets
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # SQLite configuration
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./hs_scheduler.db")
    SECRET_KEY: str = os.getenv("SECRET_KEY", secrets.token_urlsafe(32))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # SQLite specific settings
    SQLITE_POOLCLASS: str = os.getenv("SQLITE_POOLCLASS", "StaticPool")  # Use StaticPool for SQLite
    SQLITE_CONNECT_ARGS: dict = {"check_same_thread": False}  # Allow multiple threads
    
    @property
    def is_production(self):
        return not self.DEBUG
    
    @property
    def database_config(self):
        """Get database configuration with SQLite-specific settings"""
        config = {
            "url": self.DATABASE_URL,
            "connect_args": self.SQLITE_CONNECT_ARGS,
            "echo": self.DEBUG  # Log SQL queries in debug mode
        }
        
        # For SQLite, we typically don't use connection pooling
        if "sqlite" in self.DATABASE_URL:
            config["poolclass"] = None  # No connection pooling for SQLite
        
        return config

settings = Settings()