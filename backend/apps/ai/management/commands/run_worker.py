"""Background worker: AI queue, group monitoring, automatic submission, Telegram retries, periodic reports."""

import logging
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.ai import pipeline, reports
from apps.bot import deliveries
from apps.monitoring import jobs
from apps.tasks.review import auto_submit_due

logger = logging.getLogger("worker")


class Command(BaseCommand):
    help = "AI navbati va fon vazifalarini bajaradi (doimiy ishlaydi)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Navbatdagi ishlarni bir marta bajarib to'xtaydi")
        parser.add_argument("--interval", type=float, default=3.0, help="Bo'sh navbatni tekshirish oralig'i, soniya")

    def handle(self, *args, once, interval, **options):
        self.running = True
        signal.signal(signal.SIGTERM, self._stop)
        signal.signal(signal.SIGINT, self._stop)
        logger.info("Worker ishga tushdi.")
        last_slow = float("-inf")  # run the timed jobs right after the start
        while self.running:
            if not once:
                close_old_connections()
            self._safely(auto_submit_due)
            self._safely(deliveries.retry_due)
            busy = self._safely(pipeline.process_next)
            busy = self._safely(jobs.process_next) or busy
            if time.monotonic() - last_slow > 300 or once:
                self._safely(reports.build_scheduled)
                self._safely(jobs.run_periodic)
                last_slow = time.monotonic()
            if busy:
                continue
            if once:
                break
            time.sleep(interval)
        logger.info("Worker to'xtadi.")

    def _stop(self, *args):
        # The current report is finished first.
        self.running = False

    @staticmethod
    def _safely(job):
        try:
            return job()
        except Exception:  # noqa: BLE001 — one failing job must not stop the others
            logger.exception("Worker xatosi: %s", job.__name__)
            return None
