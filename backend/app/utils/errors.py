from typing import Optional


class ExternalAPIError(Exception):
    """
    Raised when external API calls fail
    """
    def __init__(self, message: str, service: str, status_code: Optional[int] = None, response: Optional[dict] = None):
        super().__init__(message)
        self.service = service
        self.status_code = status_code
        self.response = response

    def __str__(self):
        base_msg = f"{self.service} API Error: {super().__str__()}"
        if self.status_code:
            base_msg += f" (Status: {self.status_code})"
        return base_msg


class LLMError(Exception):
    """
    Raised when LLM calls fail or return unexpected responses
    """
    def __init__(self, message: str, model_name: Optional[str] = None, call_type: Optional[str] = None,
                 request_payload: Optional[dict] = None, response_payload: Optional[dict] = None):
        super().__init__(message)
        self.model_name = model_name
        self.call_type = call_type
        self.request_payload = request_payload
        self.response_payload = response_payload

    def __str__(self):
        base_msg = f"LLM Error: {super().__str__()}"
        if self.model_name:
            base_msg += f" (Model: {self.model_name})"
        if self.call_type:
            base_msg += f" (Call: {self.call_type})"
        return base_msg


class DataMissingError(Exception):
    """
    Raised when required data is missing or incomplete
    """
    def __init__(self, message: str, symbol: Optional[str] = None, field: Optional[str] = None,
                 source: Optional[str] = None):
        super().__init__(message)
        self.symbol = symbol
        self.field = field
        self.source = source

    def __str__(self):
        base_msg = f"Data Missing Error: {super().__str__()}"
        if self.symbol:
            base_msg += f" (Symbol: {self.symbol})"
        if self.field:
            base_msg += f" (Field: {self.field})"
        if self.source:
            base_msg += f" (Source: {self.source})"
        return base_msg


class TradingLogicError(Exception):
    """
    Raised when trading logic encounters an error
    """
    def __init__(self, message: str, symbol: Optional[str] = None, strategy: Optional[str] = None):
        super().__init__(message)
        self.symbol = symbol
        self.strategy = strategy

    def __str__(self):
        base_msg = f"Trading Logic Error: {super().__str__()}"
        if self.symbol:
            base_msg += f" (Symbol: {self.symbol})"
        if self.strategy:
            base_msg += f" (Strategy: {self.strategy})"
        return base_msg


class ConfigurationError(Exception):
    """
    Raised when there's a configuration issue
    """
    def __init__(self, message: str, config_key: Optional[str] = None):
        super().__init__(message)
        self.config_key = config_key

    def __str__(self):
        base_msg = f"Configuration Error: {super().__str__()}"
        if self.config_key:
            base_msg += f" (Config: {self.config_key})"
        return base_msg


class ValidationError(Exception):
    """
    Raised when data validation fails
    """
    def __init__(self, message: str, field: Optional[str] = None, value: Optional[str] = None):
        super().__init__(message)
        self.field = field
        self.value = value

    def __str__(self):
        base_msg = f"Validation Error: {super().__str__()}"
        if self.field:
            base_msg += f" (Field: {self.field})"
        if self.value:
            base_msg += f" (Value: {self.value})"
        return base_msg


class RiskManagementError(Exception):
    """
    Raised when risk management checks fail
    """
    def __init__(self, message: str, symbol: Optional[str] = None, position: Optional[dict] = None):
        super().__init__(message)
        self.symbol = symbol
        self.position = position

    def __str__(self):
        base_msg = f"Risk Management Error: {super().__str__()}"
        if self.symbol:
            base_msg += f" (Symbol: {self.symbol})"
        return base_msg


class DatabaseError(Exception):
    """
    Raised when database operations fail
    """
    def __init__(self, message: str, table: Optional[str] = None, operation: Optional[str] = None):
        super().__init__(message)
        self.table = table
        self.operation = operation

    def __str__(self):
        base_msg = f"Database Error: {super().__str__()}"
        if self.table:
            base_msg += f" (Table: {self.table})"
        if self.operation:
            base_msg += f" (Operation: {self.operation})"
        return base_msg


class SchedulerError(Exception):
    """
    Raised when scheduler operations fail
    """
    def __init__(self, message: str, task: Optional[str] = None, schedule: Optional[str] = None):
        super().__init__(message)
        self.task = task
        self.schedule = schedule

    def __str__(self):
        base_msg = f"Scheduler Error: {super().__str__()}"
        if self.task:
            base_msg += f" (Task: {self.task})"
        if self.schedule:
            base_msg += f" (Schedule: {self.schedule})"
        return base_msg


def handle_exception(exception: Exception, context: str = "") -> None:
    """
    Generic function to handle exceptions with context
    """
    from app.core.logging_config import get_logger
    logger = get_logger(__name__)

    logger.error(
        f"Exception in {context}: {type(exception).__name__}: {exception}",
        extra={
            "exception_type": type(exception).__name__,
            "context": context
        }
    )