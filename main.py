import os
import signal
import time
from dotenv import load_dotenv

load_dotenv()

from src import logger
from src.env import validate
from src.core.analyzer import find_bets
from src.core.dedup import filter_new, mark_sent
from src.bot.telegram import send_bets

logger.setup(os.getenv("LOG_LEVEL", "INFO"))
log = logger.get(__name__)

INTERVAL = int(os.getenv("SCAN_INTERVAL_MINUTES", "60")) * 60

_shutdown = False


def _handle_signal(signum, frame):
    global _shutdown
    log.info("Shutdown signal received — finishing current cycle")
    _shutdown = True


signal.signal(signal.SIGTERM, _handle_signal)
signal.signal(signal.SIGINT, _handle_signal)


def _heartbeat() -> None:
    open("/tmp/meteop.heartbeat", "w").close()


def run() -> None:
    log.info("Starting scan")
    try:
        bets = find_bets()
        new_bets = filter_new(bets)
        if new_bets:
            send_bets(new_bets)
            mark_sent(new_bets)
        else:
            log.info("No new signals")
    except Exception as e:
        log.error(f"Scan error: {e}", exc_info=True)
    finally:
        _heartbeat()
    log.info("Scan complete")


if __name__ == "__main__":
    validate()
    run()
    while not _shutdown:
        log.info(f"Next scan in {INTERVAL // 60} min")
        # sleep in 1s increments to respond to SIGTERM quickly
        for _ in range(INTERVAL):
            if _shutdown:
                break
            time.sleep(1)
        if not _shutdown:
            run()
    log.info("Bot stopped")
