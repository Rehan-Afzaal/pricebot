from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class Option(BaseModel):
    module: str
    code: str
    description: str
    price_delta: Optional[Decimal]


class PricedProduct(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    
    product_series: str
    model_code: str
    currency: str = Field(default="EUR")
    base_price: Optional[Decimal]
    options: List[Option]
    computed: dict = Field(default_factory=lambda: {"total_price": None, "lead_time_weeks": None})
    source: dict  # {"document_name": "...", "page": 1} 