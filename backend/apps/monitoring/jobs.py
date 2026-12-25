"""What the worker does for the monitoring. Several workers may run: every row is claimed by one of them."""

import logging

from . import fingerprints, intake, portfolio, protocols, rating
from .models import Intake, Portfolio, Protocol

logger = logging.getLogger(__name__)

QUEUES = ((Intake, intake.process), (Protocol, protocols.process), (Portfolio, portfolio.process))


def process_next() -> bool:
    """One row of every queue. False when nothing is waiting."""
    busy = False
    for model, handler in QUEUES:
        row = model.claim()
        if row is not None:
            busy = True
            handler(row)
    return busy


def run_periodic() -> None:
    for job in (rating.send_scheduled, fingerprints.remember_missing):
        try:
            job()
        except Exception:  # noqa: BLE001 — one failing job must not stop the other
            logger.exception("Monitoring vazifasida xato: %s", job.__name__)
