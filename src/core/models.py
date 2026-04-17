from dataclasses import dataclass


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
    ensemble_n: int

    @property
    def edge_pct(self) -> str:
        return f"{self.edge:+.1%}"

    @property
    def mean_str(self) -> str:
        return f"{self.ensemble_mean:.1f}{self.unit}"
