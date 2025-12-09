from typing import Dict, Optional
from datetime import datetime
from app.db.models import Scan
from app.db.crud.crud_scans import get_latest_scan


class ControlService:
    """
    Service for scan control and panic mode functionality
    - Track scan loop status
    - Enable/disable scan loop
    - Activate/dectivate panic mode
    """

    def __init__(self, db_session):
        self.db = db_session
        self.scan_enabled = True  # Default to enabled
        self.panic_mode = False   # Default to off
        self.scheduler = None     # Will be set by the scheduler

    def set_scheduler(self, scheduler):
        """
        Set the scheduler reference so we can enable/disable scanning
        """
        self.scheduler = scheduler

    def enable_scanning(self) -> bool:
        """
        Enable the 15-minute scan loop
        """
        self.scan_enabled = True
        if self.scheduler:
            self.scheduler.enable_scan_loop()
        return True

    def disable_scanning(self) -> bool:
        """
        Disable the 15-minute scan loop
        """
        self.scan_enabled = False
        if self.scheduler:
            self.scheduler.disable_scan_loop()
        return True

    def activate_panic_mode(self) -> bool:
        """
        Activate panic mode - immediately stops scanning and exit alerts
        """
        self.panic_mode = True
        if self.scheduler:
            self.scheduler.stop_all_loops()
        # Additional panic mode actions can be added here
        return True

    def deactivate_panic_mode(self) -> bool:
        """
        Deactivate panic mode - resume normal operations
        """
        self.panic_mode = False
        if self.scheduler:
            self.scheduler.resume_all_loops()
        # Additional deactivation actions can be added here
        return True

    def get_control_status(self) -> Dict:
        """
        Get the current control status
        """
        latest_scan = get_latest_scan(self.db)

        scan_info = None
        if latest_scan:
            scan_info = {
                "id": latest_scan.id,
                "started_at": latest_scan.started_at,
                "completed_at": latest_scan.completed_at,
                "status": latest_scan.status
            }

        return {
            "scan_enabled": self.scan_enabled,
            "panic_mode": self.panic_mode,
            "last_scan": scan_info,
            "last_sentiment_refresh": datetime.utcnow(),  # Would be retrieved from actual state
            "market_open": self._is_market_open()  # Check market hours
        }

    def _is_market_open(self) -> bool:
        """
        Check if the US market is currently open based on market hours
        """
        from app.core.market_hours import is_market_open
        return is_market_open(datetime.utcnow())