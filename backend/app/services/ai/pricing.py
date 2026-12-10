import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModelPrice:
    model: str
    input_per_million_usd: float
    output_per_million_usd: float


@dataclass(frozen=True)
class PricingTable:
    usd_to_inr: float
    pricing_date: str
    prices: dict[str, ModelPrice]

    def get(self, model: str) -> ModelPrice | None:
        return self.prices.get(model)


def load_pricing(path: Path) -> PricingTable:
    data = json.loads(path.read_text(encoding="utf-8"))
    prices = {
        name: ModelPrice(
            name, float(p["input_per_million_usd"]), float(p["output_per_million_usd"])
        )
        for name, p in data["models"].items()
    }
    return PricingTable(float(data["usd_to_inr"]), str(data["pricing_date"]), prices)


def cost_usd(price: ModelPrice, input_tokens: int, output_tokens: int) -> float:
    """(input tokens × input price per 1M + output tokens × output price per 1M) / 1,000,000"""
    return (
        input_tokens * price.input_per_million_usd + output_tokens * price.output_per_million_usd
    ) / 1_000_000
