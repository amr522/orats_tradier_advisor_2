import logging
import sys
from logging.handlers import RotatingFileHandler
from datetime import datetime
from pathlib import Path
from app.core.config import settings


def setup_logging():
    """
    Configure logging for the application
    """
    # Clear any existing handlers
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    # Set the root logger level
    logging.basicConfig(level=getattr(logging, settings.log_level.upper()))

    # Create a formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    )

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, settings.log_level.upper()))
    console_handler.setFormatter(formatter)

    # Add handlers to root logger
    logging.root.addHandler(console_handler)

    # Add file handler if path specified
    if settings.log_file_path:
        # Create logs directory if it doesn't exist
        log_path = Path(settings.log_file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # Create rotating file handler
        file_handler = RotatingFileHandler(
            settings.log_file_path,
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        file_handler.setLevel(getattr(logging, settings.log_level.upper()))
        file_handler.setFormatter(formatter)
        logging.root.addHandler(file_handler)

    # Set specific loggers to INFO level
    logging.getLogger('uvicorn').setLevel(logging.INFO)
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)  # Reduce SQLAlchemy noise


def get_logger(name: str) -> logging.Logger:
    """
    Get a named logger
    """
    logger = logging.getLogger(name)
    return logger


# Initialize logging when module is imported
setup_logging()


class DBHandler(logging.Handler):
    """
    Custom logging handler to write logs to the database
    """
    def __init__(self, db_session):
        super().__init__()
        self.db_session = db_session

    def emit(self, record):
        """
        Emit a log record to the database
        """
        from app.db.models import Log

        log_entry = Log(
            level=record.levelname,
            source=record.name,
            message=record.getMessage(),
            details={
                'module': record.module,
                'function': record.funcName,
                'line_number': record.lineno,
                'thread': record.thread,
                'process': record.process
            },
            created_at=datetime.utcnow()
        )

        # Add to session but don't commit (let caller handle transactions)
        self.db_session.add(log_entry)