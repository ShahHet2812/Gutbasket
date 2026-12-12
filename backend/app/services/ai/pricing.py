import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class ModelPrice:
    model: str
    input_per_million_usd: float
    output_per_million_usd: float
    source_url: str = ""
    verified_on: date | None = None
    billing_notes: str = ""


@dataclass(frozen=True)
class PricingTable:
    usd_to_inr: float
    fx_source: str
    fx_as_of: date | None
    max_price_age_days: int
    prices: dict[str, ModelPrice]

    def get(self, model: str) -> ModelPrice | None:
        return self.prices.get(model)

    def problems(self, model: str, today: date) -> list[str]:
        """Why this model's cost cannot be trusted for a live run today. Empty = OK."""
        price = self.get(model)
        if price is None:
            return [f"no price for model '{model}' in config/model_pricing.json"]
        issues = []
        if price.verified_on is None:
            issues.append(f"price for '{model}' has never been verified (verified_on is null)")
        elif (today - price.verified_on).days > self.max_price_age_days:
            issues.append(
                f"price for '{model}' was verified on {price.verified_on}, more than "
                f"{self.max_price_age_days} days ago"
            )
        if self.fx_as_of is None or not self.fx_source:
            issues.append("USD→INR rate has no source/date")
        elif (today - self.fx_as_of).days > self.max_price_age_days:
            issues.append(
                f"USD→INR rate is from {self.fx_as_of}, more than {self.max_price_age_days} days ago"
            )
        return issues


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def load_pricing(path: Path) -> PricingTable:
    data = json.loads(path.read_text(encoding="utf-8"))
    prices = {
        name: ModelPrice(
            name,
            float(p["input_per_million_usd"]),
            float(p["output_per_million_usd"]),
            p.get("source_url", ""),
            _date(p.get("verified_on")),
            p.get("billing_notes", ""),
        )
        for name, p in data["models"].items()
    }
    currency = data["currency"]
    return PricingTable(
        usd_to_inr=float(currency["usd_to_inr"]),
        fx_source=str(currency.get("source", "")),
        fx_as_of=_date(currency.get("as_of")),
        max_price_age_days=int(data.get("max_price_age_days", 30)),
        prices=prices,
    )


def cost_usd(price: ModelPrice, input_tokens: int, output_tokens: int) -> float:
    """(input tokens × input price per 1M + output tokens × output price per 1M) / 1,000,000"""
    return (
        input_tokens * price.input_per_million_usd + output_tokens * price.output_per_million_usd
    ) / 1_000_000
