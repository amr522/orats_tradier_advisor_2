import asyncio
import threading
from datetime import datetime, timedelta
from typing import Callable, Dict, Optional, List
from app.core.market_hours import is_market_open, is_regular_market_hours
from app.utils.time_utils import is_market_open_at_time
import time
import logging
from concurrent.futures import ThreadPoolExecutor


class Scheduler:
    """
    Orchestrates the various scheduled tasks:
    - 15-min market scan during market hours
    - Hourly sentiment refresh during market hours + at open + events
    - Daily macro refresh (early morning)
    - Overnight gap checks at open
    """

    def __init__(self,
                 advisor_service,
                 sentiment_service,
                 macro_service,
                 positions_service,
                 control_service=None):
        self.advisor_service = advisor_service
        self.sentiment_service = sentiment_service
        self.macro_service = macro_service
        self.positions_service = positions_service
        self.control_service = control_service
        self.scan_enabled = True
        self.panic_mode = False
        self.running = False
        self.tasks = []
        self.executor = ThreadPoolExecutor(max_workers=5)
        self.logger = logging.getLogger(__name__)

        # Configuration values (would come from settings)
        self.scan_interval_minutes = 15
        self.sentiment_refresh_minutes = 60
        self.macro_refresh_time = "07:30"  # 7:30 AM EST
        self.market_open_time = "09:30"    # 9:30 AM EST
        self.market_close_time = "16:00"   # 4:00 PM EST
        self.market_timezone = "US/Eastern"

    def start_all_loops(self):
        """
        Start all scheduled loops
        """
        self.running = True

        # Start the scan loop
        scan_task = asyncio.create_task(self.start_scan_loop())
        self.tasks.append(scan_task)

        # Start the sentiment refresh loop
        sentiment_task = asyncio.create_task(self.start_sentiment_refresh_loop())
        self.tasks.append(sentiment_task)

        # Start the macro refresh loop
        macro_task = asyncio.create_task(self.start_macro_refresh_loop())
        self.tasks.append(macro_task)

        # Start the gap check loop
        gap_task = asyncio.create_task(self.start_gap_check_loop())
        self.tasks.append(gap_task)

        self.logger.info("All scheduler loops started")

    def stop_all_loops(self):
        """
        Stop all scheduled loops
        """
        self.running = False
        self.scan_enabled = False
        self.panic_mode = True

        # Cancel all tasks
        for task in self.tasks:
            if not task.done():
                task.cancel()

        self.tasks.clear()
        self.executor.shutdown(wait=True)
        self.logger.info("All scheduler loops stopped")

    def enable_scan_loop(self):
        """
        Enable the scan loop
        """
        self.scan_enabled = True
        self.logger.info("Scan loop enabled")

    def disable_scan_loop(self):
        """
        Disable the scan loop
        """
        self.scan_enabled = False
        self.logger.info("Scan loop disabled")

    def resume_all_loops(self):
        """
        Resume all loops (exit panic mode)
        """
        self.panic_mode = False
        self.scan_enabled = True
        self.start_all_loops()
        self.logger.info("All loops resumed")

    async def start_scan_loop(self):
        """
        15-min market scan during market hours
        """
        while self.running and not self.panic_mode:
            current_time = datetime.now()

            # Check if market is open
            if is_market_open(current_time) and self.scan_enabled:
                try:
                    self.logger.info(f"Running market scan at {current_time}")
                    await self.advisor_service.run_market_scan()
                except Exception as e:
                    self.logger.error(f"Error running market scan: {str(e)}")
            else:
                self.logger.debug(f"Skipping scan at {current_time} - market closed or scanning disabled")

            # Wait for the next scan interval (15 minutes)
            await asyncio.sleep(self.scan_interval_minutes * 60)

    async def start_sentiment_refresh_loop(self):
        """
        Hourly sentiment refresh during market hours + at open + events
        """
        while self.running and not self.panic_mode:
            current_time = datetime.now()

            # Check if market is open
            if is_market_open(current_time):
                try:
                    self.logger.info(f"Refreshing sentiment at {current_time}")
                    await self.sentiment_service.refresh_sentiment_for_universe()
                except Exception as e:
                    self.logger.error(f"Error refreshing sentiment: {str(e)}")
            else:
                self.logger.debug(f"Skipping sentiment refresh at {current_time} - market closed")

            # Wait for the next refresh interval (60 minutes)
            await asyncio.sleep(self.sentiment_refresh_minutes * 60)

    async def start_macro_refresh_loop(self):
        """
        Daily macro refresh (early morning)
        """
        while self.running and not self.panic_mode:
            current_time = datetime.now()

            # Check if it's approximately the right time for macro refresh
            refresh_time = datetime.strptime(self.macro_refresh_time, "%H:%M").time()
            actual_refresh_time = current_time.replace(hour=refresh_time.hour, minute=refresh_time.minute, second=0, microsecond=0)

            # If it's time for macro refresh (or within a few minutes of it)
            if (actual_refresh_time <= current_time < actual_refresh_time + timedelta(minutes=5)):
                try:
                    self.logger.info(f"Refreshing macro data at {current_time}")
                    await self.macro_service.refresh_daily_macro()

                    # Wait until the next day to refresh again
                    tomorrow = current_time.date() + timedelta(days=1)
                    next_refresh = datetime.combine(tomorrow, refresh_time)
                    sleep_seconds = (next_refresh - current_time).total_seconds()

                    # Sleep until next refresh time
                    await asyncio.sleep(min(sleep_seconds, 24 * 3600))  # Max 24 hours to avoid huge sleeps
                    continue
                except Exception as e:
                    self.logger.error(f"Error refreshing macro data: {str(e)}")

            # Wait a bit before checking again
            await asyncio.sleep(60)  # Check every minute if it's time

    async def start_gap_check_loop(self):
        """
        Gap check at market open
        """
        while self.running and not self.panic_mode:
            current_time = datetime.now()

            # Check if it's approximately market open time
            market_open_time = datetime.strptime(self.market_open_time, "%H:%M").time()
            actual_open_time = current_time.replace(hour=market_open_time.hour, minute=market_open_time.minute, second=0, microsecond=0)

            # If it's market open time (or within a few minutes of it)
            if (actual_open_time <= current_time < actual_open_time + timedelta(minutes=10)):
                try:
                    self.logger.info(f"Running gap check at market open: {current_time}")

                    # Get open positions
                    positions = self.positions_service.get_open_positions()

                    # Run gap check for positions
                    await self._run_gap_check_for_positions(positions)

                    # Wait until the next day to check again
                    tomorrow = current_time.date() + timedelta(days=1)
                    next_open = datetime.combine(tomorrow, market_open_time)
                    sleep_seconds = (next_open - current_time).total_seconds()

                    # Sleep until next market open time
                    await asyncio.sleep(min(sleep_seconds, 24 * 3600))  # Max 24 hours to avoid huge sleeps
                    continue
                except Exception as e:
                    self.logger.error(f"Error running gap check: {str(e)}")

            # Wait a bit before checking again
            await asyncio.sleep(60)  # Check every minute if it's market open time

    async def _run_gap_check_for_positions(self, positions):
        """
        Run gap check for all open positions
        """
        # For each position, check if there was a significant gap move overnight
        for position in positions:
            try:
                # Get yesterday's close and today's open for the symbol
                # This would require historical data access
                # Calculate gap move in ATR terms
                gap_size_in_atr = await self._calculate_gap_size_in_atr(position.symbol.ticker)

                # If gap is significant (> 1.5 ATR), run exit evaluation
                if gap_size_in_atr > 1.5:
                    self.logger.info(f"Significant gap detected for {position.symbol.ticker}, running exit evaluation")

                    # Run exit evaluation for this position
                    exit_result = await self.positions_service.evaluate_exit_signals_for_positions([position])
                    # Process the exit result as needed
            except Exception as e:
                self.logger.error(f"Error running gap check for position {position.id}: {str(e)}")

    async def _calculate_gap_size_in_atr(self, symbol: str) -> float:
        """
        Calculate the gap size in ATR units for a symbol
        """
        # This would require historical price data to calculate
        # For now, return a placeholder value
        return 0.0  # Placeholder - in real implementation, calculate the actual gap

    def get_schedule_status(self) -> Dict:
        """
        Get the status of all scheduled tasks
        """
        return {
            "scan_enabled": self.scan_enabled,
            "panic_mode": self.panic_mode,
            "running": self.running,
            "tasks_running": len([t for t in self.tasks if not t.done()])
        }


# Global scheduler instance
_scheduler = None
_scheduler_lock = threading.Lock()


def get_current_scheduler() -> 'Scheduler':
    """
    Get the current scheduler instance
    """
    global _scheduler
    if _scheduler is None:
        with _scheduler_lock:
            if _scheduler is None:
                from app.api.deps import build_services_for_scheduler

                advisor_service, sentiment_service, macro_service, positions_service = build_services_for_scheduler()

                _scheduler = Scheduler(
                    advisor_service=advisor_service,
                    sentiment_service=sentiment_service,
                    macro_service=macro_service,
                    positions_service=positions_service
                )
    return _scheduler


def get_scheduler_status() -> Dict:
    """
    Get scheduler status (standalone function)
    """
    scheduler = get_current_scheduler()
    return scheduler.get_schedule_status()


def toggle_scanning(enable: bool) -> bool:
    """
    Toggle scanning on/off (standalone function)
    """
    scheduler = get_current_scheduler()
    if enable:
        scheduler.enable_scan_loop()
    else:
        scheduler.disable_scan_loop()
    return scheduler.scan_enabled


def activate_panic_mode() -> bool:
    """
    Activate panic mode (standalone function)
    """
    scheduler = get_current_scheduler()
    scheduler.panic_mode = True
    scheduler.scan_enabled = False
    return scheduler.panic_mode


def deactivate_panic_mode() -> bool:
    """
    Deactivate panic mode (standalone function)
    """
    scheduler = get_current_scheduler()
    scheduler.panic_mode = False
    scheduler.scan_enabled = True
    return scheduler.panic_mode
