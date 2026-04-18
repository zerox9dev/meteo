import math
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Bet:
    city: str
    date: str
    label: str
    unit: str
    market_price: float
    forecast_prob: float
    edge: float
    ensemble_mean: float
    ensemble_std: float
    ensemble_n: int
    event_slug: str
    end_date: str               # ISO format
    metar_temp: float | None = None  # current ASOS observation, same network as resolution source

    @property
    def edge_pct(self) -> str:
        return f"{self.edge:+.1%}"

    @property
    def mean_str(self) -> str:
        return f"{self.ensemble_mean:.1f}{self.unit}"

    @property
    def kelly(self) -> float:
        # fraction of bankroll suggested by Kelly criterion
        if self.market_price >= 1:
            return 0.0
        return (self.forecast_prob - self.market_price) / (1 - self.market_price)

    @property
    def signal_strength(self) -> str:
        k = self.kelly
        if k >= 0.35:
            return "🔥 Strong"
        if k >= 0.15:
            return "⚡ Medium"
        return "💡 Weak"

    @property
    def confidence(self) -> str:
        # based on ensemble spread — tighter = more confident
        if self.ensemble_std <= 1.5:
            return "🎯 High"
        if self.ensemble_std <= 3.0:
            return "📊 Medium"
        return "🌫 Low"

    @property
    def market_url(self) -> str:
        return f"https://polymarket.com/event/{self.event_slug}"

    @property
    def time_left(self) -> str:
        try:
            end = datetime.fromisoformat(self.end_date.replace("Z", "+00:00"))
            if end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
            delta = end - datetime.now(timezone.utc)
            if delta.total_seconds() <= 0:
                return "closed"
            h = int(delta.total_seconds() // 3600)
            m = int((delta.total_seconds() % 3600) // 60)
            return f"{h}h {m}m"
        except Exception:
            return self.end_date[:10]
