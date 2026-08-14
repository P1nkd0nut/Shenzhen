import time
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Union

from .models import (
    CalculateQuoteInput,
    GetCustomerHistoryInput,
    QueryInventoryInput,
    QuoteItem,
)

# Mock databases
INVENTORY_DB = {
    "P101": {"name": "Pro Wireless Mouse", "in_stock": 25, "reserved": 5, "available": 20, "price": 49.99},
    "P102": {"name": "Mechanical Keyboard", "in_stock": 12, "reserved": 2, "available": 10, "price": 89.99},
    "P103": {"name": "UltraWide 34\" Monitor", "in_stock": 4, "reserved": 1, "available": 3, "price": 349.99},
    "P104": {"name": "USB-C Multiport Dock", "in_stock": 50, "reserved": 10, "available": 40, "price": 59.99},
}

CUSTOMER_DB = {
    "C1001": {
        "name": "Alice Johnson",
        "email": "alice.j@example.com",
        "segment": "Enterprise",
        "orders": [
            {"order_id": "ORD-8821", "date": "2026-05-10", "total": 179.98, "status": "Delivered"},
            {"order_id": "ORD-9014", "date": "2026-07-22", "total": 349.99, "status": "Shipped"}
        ]
    },
    "C1002": {
        "name": "Bob Smith",
        "email": "bob.smith@example.com",
        "segment": "Retail",
        "orders": [
            {"order_id": "ORD-5412", "date": "2026-02-14", "total": 49.99, "status": "Delivered"}
        ]
    }
}

# Configuration for simulated errors
active_errors = {
    "query_inventory": None,     # e.g., "timeout", "db_error"
    "get_customer_history": None, # e.g., "auth_error", "not_found"
    "calculate_quote": None       # e.g., "calculation_error"
}

def set_injected_error(tool_name: str, error_type: Optional[str]):
    """Configures a simulated error for a specific tool."""
    if tool_name in active_errors:
        active_errors[tool_name] = error_type

# Tool Implementations
def query_inventory(product_id: str, warehouse_id: Optional[str] = None) -> Dict:
    """Check product stock availability and pricing info."""
    # Check simulated error
    err = active_errors.get("query_inventory")
    if err == "timeout":
        time.sleep(3)
        raise TimeoutError("Connection to inventory database timed out (simulated).")
    elif err == "db_error":
        raise Exception("Database Connection Failure: error code 1045 (simulated).")

    product_id = product_id.upper()
    if product_id not in INVENTORY_DB:
        return {"error": f"Product '{product_id}' not found in database."}
    
    prod = INVENTORY_DB[product_id]
    return {
        "product_id": product_id,
        "name": prod["name"],
        "in_stock": prod["in_stock"],
        "reserved": prod["reserved"],
        "available": prod["available"],
        "price": prod["price"]
    }

def get_customer_history(customer_id: str) -> Dict:
    """Retrieve customer profile and purchase history."""
    err = active_errors.get("get_customer_history")
    if err == "auth_error":
        raise PermissionError("Access Denied: Agent token lacks read permissions for customer PII (simulated).")
    elif err == "not_found":
        return {"error": f"Customer '{customer_id}' not found in database."}

    customer_id = customer_id.upper()
    if customer_id not in CUSTOMER_DB:
        return {"error": f"Customer '{customer_id}' not found."}
    
    return {
        "customer_id": customer_id,
        **CUSTOMER_DB[customer_id]
    }

def calculate_quote(
    items: List[Dict],
    customer_id: str,
    discount_code: Optional[str] = None,
    *,
    today: date | None = None,
) -> Dict:
    """Generate a total price quotation based on customer segment discounts and inventory pricing."""
    err = active_errors.get("calculate_quote")
    if err == "calculation_error":
        raise ArithmeticError("Internal Calculator Error: Division by zero or NaN error (simulated).")

    request = CalculateQuoteInput.model_validate(
        {
            "items": items,
            "customer_id": customer_id,
            "discount_code": discount_code,
        }
    )

    customer_id = request.customer_id
    if customer_id not in CUSTOMER_DB:
        raise ValueError(f"Customer '{customer_id}' not found")

    discount_multiplier = Decimal("1.00")
    
    # Customer Segment discounts
    if customer_id in CUSTOMER_DB:
        segment = CUSTOMER_DB[customer_id]["segment"]
        if segment == "Enterprise":
            discount_multiplier = Decimal("0.90")
    
    # Promo code discount
    if request.discount_code == "DISCOUNT10":
        discount_multiplier *= Decimal("0.90")
    elif request.discount_code == "DISCOUNT20":
        discount_multiplier *= Decimal("0.80")

    subtotal = Decimal("0.00")
    detailed_items = []

    for item in request.items:
        prod_id = item.product_id
        qty = item.quantity

        if prod_id not in INVENTORY_DB:
            raise ValueError(f"Product '{prod_id}' not found")

        available = INVENTORY_DB[prod_id]["available"]
        if qty > available:
            raise ValueError(
                f"Product '{prod_id}' has only {available} available; requested {qty}"
            )

        price = Decimal(str(INVENTORY_DB[prod_id]["price"]))
        item_total = price * qty
        subtotal += item_total
        
        detailed_items.append({
            "product_id": prod_id,
            "name": INVENTORY_DB[prod_id]["name"],
            "unit_price": price,
            "quantity": qty,
            "item_total": item_total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        })

    subtotal = subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = (subtotal * discount_multiplier).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    discount_amount = subtotal - total
    applied_percent = ((Decimal("1.00") - discount_multiplier) * Decimal("100")).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    valid_until = (today or date.today()) + timedelta(days=7)

    return {
        "customer_id": customer_id,
        "items": detailed_items,
        "subtotal": subtotal,
        "discount_amount": discount_amount,
        "total": total,
        "applied_discount_percent": applied_percent,
        "discount_code": request.discount_code,
        "valid_until": valid_until.isoformat(),
    }

# Persistent Long-Term Memory File Configuration
import os
import json
MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "customer_memories.json")

# Initialize default memories or load from file
if os.path.exists(MEMORY_FILE):
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            CUSTOMER_MEMORIES = json.load(f)
    except Exception:
        CUSTOMER_MEMORIES = {}
else:
    CUSTOMER_MEMORIES = {
        "C1001": ["Prefers email receipts.", "Requires 34-inch monitors for developers.", "Always apply DISCOUNT10 promo code if requested."],
        "C1002": ["Likes high priority support.", "Prefers UPS shipping."]
    }
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(CUSTOMER_MEMORIES, f, indent=4)
    except Exception:
        pass

def fetch_customer_memories(customer_id: str) -> Dict:
    """Retrieve long-term factual memories and preferences for a customer ID."""
    customer_id = customer_id.upper()
    memories = CUSTOMER_MEMORIES.get(customer_id, [])
    return {"customer_id": customer_id, "memories": memories}

def remember_customer_fact(customer_id: str, fact: str) -> Dict:
    """Write/save a new factual note or preference for a customer ID."""
    customer_id = customer_id.upper()
    if customer_id not in CUSTOMER_MEMORIES:
        CUSTOMER_MEMORIES[customer_id] = []
    
    # Avoid duplicate facts
    if fact not in CUSTOMER_MEMORIES[customer_id]:
        CUSTOMER_MEMORIES[customer_id].append(fact)
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(CUSTOMER_MEMORIES, f, indent=4)
        except Exception:
            pass
            
    return {"status": "success", "message": f"Successfully remembered fact for {customer_id}: '{fact}'"}


# Tool registration map for execution lookup
TOOLS_REGISTRY = {
    "query_inventory": query_inventory,
    "get_customer_history": get_customer_history,
    "calculate_quote": calculate_quote,
    "fetch_customer_memories": fetch_customer_memories,
    "remember_customer_fact": remember_customer_fact
}

TOOLS_METADATA = [
    {
        "name": "query_inventory",
        "description": "Check inventory levels and price for a specific product ID (e.g. P101, P102). Returns available stock, reserved stock, and unit price.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string", "description": "The unique product code, e.g., P101"},
                "warehouse_id": {"type": "string", "description": "Optional warehouse filter", "default": None}
            },
            "required": ["product_id"]
        }
    },
    {
        "name": "get_customer_history",
        "description": "Lookup customer account info and order history by customer ID (e.g. C1001, C1002). Returns customer name, segment, and recent orders.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer unique ID, e.g., C1001"}
            },
            "required": ["customer_id"]
        }
    },
    {
        "name": "calculate_quote",
        "description": "Calculate a custom quote for a list of items and a customer. Generates subtotal, segment/promo discounts, and grand total. Required arguments: items, customer_id.",
        "parameters": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "List of dictionary items, each with 'product_id' and 'quantity' keys",
                    "items": {
                        "type": "object",
                        "properties": {
                            "product_id": {"type": "string"},
                            "quantity": {"type": "integer"}
                        },
                        "required": ["product_id", "quantity"]
                    }
                },
                "customer_id": {"type": "string", "description": "Customer ID for loyalty/segment pricing"},
                "discount_code": {"type": "string", "description": "Optional coupon/discount code, e.g. DISCOUNT10, DISCOUNT20"}
            },
            "required": ["items", "customer_id"]
        }
    },
    {
        "name": "fetch_customer_memories",
        "description": "Retrieve long-term factual memories and preferences for a customer ID (e.g., C1001). Useful for checking business preferences or rules.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer ID, e.g. C1001"}
            },
            "required": ["customer_id"]
        }
    },
    {
        "name": "remember_customer_fact",
        "description": "Save or remember a new factual preference/rule about a customer ID. Required arguments: customer_id, fact.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer ID, e.g. C1001"},
                "fact": {"type": "string", "description": "Fact or preference to remember"}
            },
            "required": ["customer_id", "fact"]
        }
    }
]
