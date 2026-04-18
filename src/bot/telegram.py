import os
import requests

from src.core.models import Bet
from src.retry import retry
from src import logger

log = logger.get(__name__)
TELEGRAM_API = "https://api.telegram.org"

_cached_chat_id: str | None = None


def _token() -> str:
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_TOKEN is not set in .env")
    return token


def _masked_token() -> str:
    t = _token()
    return f"{t[:6]}...{t[-4:]}"


def _chat_id() -> str:
    global _cached_chat_id
    if _cached_chat_id:
        return _cached_chat_id

    # offset=-1 fetches only the last update, avoids accumulating the queue
    r = requests.get(
        f"{TELEGRAM_API}/bot{_token()}/getUpdates",
        params={"offset": -1},
        timeout=10,
    )
    r.raise_for_status()
    updates = r.json().get("result", [])
    if not updates:
        raise RuntimeError("No messages to the bot — send it /start in Telegram first")

    _cached_chat_id = str(updates[-1]["message"]["chat"]["id"])
    log.debug(f"chat_id resolved (token: {_masked_token()})")
    return _cached_chat_id


@retry(times=3, delay=2.0)
def _send(text: str, reply_markup: dict | None = None) -> None:
    log.debug(f"Sending message ({len(text)} chars)")
    payload = {"chat_id": _chat_id(), "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    r = requests.post(
        f"{TELEGRAM_API}/bot{_token()}/sendMessage",
        json=payload,
        timeout=10,
    )
    if not r.ok:
        raise RuntimeError(f"Telegram {r.status_code}: {r.json().get('description')}")


def format_bet(bet: Bet) -> tuple[str, dict]:
    metar_line = (
        f"🌡 METAR now  : {bet.metar_temp:.1f}{bet.unit}\n"
        if bet.metar_temp is not None else ""
    )
    text = (
        f"{bet.signal_strength}  <b>{bet.city}</b>  —  {bet.label}\n"
        f"\n"
        f"📅 Date       : <b>{bet.date}</b>\n"
        f"⏱ Closes in  : <b>{bet.time_left}</b>\n"
        f"📈 Market     : {bet.market_price:.1%}\n"
        f"🌤 METAR hist : {bet.forecast_prob:.1%}  (avg {bet.mean_str} ±{bet.ensemble_std:.1f}{bet.unit}, n={bet.ensemble_n}d)\n"
        f"{metar_line}"
        f"🎯 Confidence : {bet.confidence}\n"
        f"📊 Edge       : <b>{bet.edge_pct}</b>\n"
        f"💰 Kelly      : <b>{bet.kelly:.1%}</b> of bankroll\n"
        f"\n"
        f"👉 <b>Buy YES</b> at {bet.market_price:.1%}"
    )
    button = {"inline_keyboard": [[{"text": "🛒 Open market", "url": bet.market_url}]]}
    return text, button


def send_bets(bets: list[Bet]) -> None:
    if not bets:
        log.info("No value bets found — skipping notification")
        return

    log.info(f"Sending {len(bets)} signals to Telegram")
    _send(f"🌡 <b>Weather Edge Scanner</b> — {len(bets)} signal(s) found")
    for bet in bets:
        text, markup = format_bet(bet)
        _send(text, reply_markup=markup)
