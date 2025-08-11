#!/usr/bin/env python3
"""
Utility functions for the PDF price list parser.
"""

from decimal import Decimal
from typing import List

from schema import PricedProduct, Option


def generate_model_code(product: PricedProduct) -> str:
    """
    Generate a comprehensive model code from base model + selected options.
    
    Format: base_model_code.option1_code.option2_code...
    Only includes options with non-null price_delta.
    """
    base_code = product.model_code
    
    # Get codes from options with prices
    option_codes = [opt.code for opt in product.options if opt.price_delta is not None]
    
    if option_codes:
        return f"{base_code}.{'.'.join(option_codes)}"
    else:
        return base_code


def calculate_total_price(product: PricedProduct) -> Decimal:
    """Calculate total price including base price and all option prices."""
    total = Decimal('0')
    
    if product.base_price:
        total += product.base_price
    
    for option in product.options:
        if option.price_delta:
            total += option.price_delta
    
    return total


def validate_price_math(product: PricedProduct) -> bool:
    """Validate that computed total matches calculated total."""
    calculated_total = calculate_total_price(product)
    computed_total = product.computed.get('total_price', Decimal('0'))
    
    if isinstance(computed_total, str):
        try:
            computed_total = Decimal(computed_total)
        except (ValueError, TypeError):
            return False
    
    return abs(calculated_total - computed_total) < Decimal('0.01')


def format_price(price: Decimal) -> str:
    """Format price as EUR string."""
    if price is None:
        return "null"
    return f"{price:.2f} €"


def get_option_summary(product: PricedProduct) -> List[str]:
    """Get a summary of options with prices."""
    summary = []
    for option in product.options:
        if option.price_delta:
            summary.append(f"{option.description}: {format_price(option.price_delta)}")
        else:
            summary.append(f"{option.description}: contact for price")
    return summary


def print_product_summary(product: PricedProduct):
    """Print a human-readable summary of the product."""
    print(f"📦 Product: {product.product_series}")
    print(f"🏷️  Model: {product.model_code}")
    print(f"💰 Base Price: {format_price(product.base_price)}")
    print(f"💱 Currency: {product.currency}")
    
    if product.options:
        print("\n🔧 Options:")
        for option in product.options:
            price_str = format_price(option.price_delta) if option.price_delta else "contact for price"
            print(f"  • {option.description} ({option.code}): {price_str}")
    
    total = calculate_total_price(product)
    print(f"\n💵 Total Price: {format_price(total)}")
    
    if product.computed.get('lead_time_weeks'):
        print(f"⏱️  Lead Time: {product.computed['lead_time_weeks']} weeks")
    
    print(f"📄 Source: {product.source['document_name']} (page {product.source['page']})") 