import json
import urllib.request
import urllib.parse

BASE_URL = "http://127.0.0.1:8000"

def post_json(path, data):
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode("utf-8"))

def get_json(path):
    with urllib.request.urlopen(f"{BASE_URL}{path}") as response:
        return json.loads(response.read().decode("utf-8"))

def stream_chat(message):
    req = urllib.request.Request(
        f"{BASE_URL}/api/chat",
        data=json.dumps({"message": message}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    steps = []
    with urllib.request.urlopen(req) as response:
        buffer = ""
        while True:
            chunk = response.read(1024)
            if not chunk:
                break
            buffer += chunk.decode("utf-8")
            while "\n\n" in buffer:
                line, buffer = buffer.split("\n\n", 1)
                if line.startswith("data: "):
                    step = json.loads(line[6:])
                    steps.append(step)
                    print(f"[{step['type'].upper()}] {step.get('content') or step.get('tool') or step.get('message')}")
    return steps

def verify_memory_integration():
    print("==================================================")
    print(" RUNNING MEMORY SYSTEM INTEGRATION SUITE")
    print("==================================================")

    # 1. Write fact (Long-term memory write)
    print("\n--- Message 1: Write a fact to long-term memory ---")
    steps_1 = stream_chat("Please remember that customer C1001 prefers DHL express shipping")
    assert any(s["type"] == "action" and s["tool"] == "remember_customer_fact" for s in steps_1)
    
    # 2. Check stock with pronoun resolution (Short-term context memory)
    print("\n--- Message 2: Check stock with customer ID pronoun resolution ('that customer') ---")
    steps_2 = stream_chat("Check stock level for product P101 for that customer")
    
    # Check that pronoun 'that customer' resolves to C1001 and triggers fetch_customer_memories
    assert any(s["type"] == "action" and s["tool"] == "fetch_customer_memories" for s in steps_2)
    fetch_step = [s for s in steps_2 if s["type"] == "action" and s["tool"] == "fetch_customer_memories"][0]
    print("Resolved Customer ID:", fetch_step["arguments"]["customer_id"])
    assert fetch_step["arguments"]["customer_id"] == "C1001"
    
    # Verify new memory is printed in the answer
    final_ans_2 = [s for s in steps_2 if s["type"] == "final_answer"][0]["content"]
    print("Agent Output 2:\n", final_ans_2)
    assert "DHL express shipping" in final_ans_2

    # 3. Quote with adaptive planning (Long-term memory read updates quote params)
    print("\n--- Message 3: Calculate quote with adaptive DISCOUNT10 application from customer memories ---")
    # We ask for a quote without specifying the discount code. The agent must read it from C1001 memories!
    steps_3 = stream_chat("Calculate a quote for product P102 for him")
    
    # Verify C1001 was resolved from history
    quote_step = [s for s in steps_3 if s["type"] == "action" and s["tool"] == "calculate_quote"][0]
    print("Quote Args:", quote_step["arguments"])
    assert quote_step["arguments"]["customer_id"] == "C1001"
    
    # Verify DISCOUNT10 was automatically injected from the customer's memory rules
    assert quote_step["arguments"]["discount_code"] == "DISCOUNT10"
    
    final_ans_3 = [s for s in steps_3 if s["type"] == "final_answer"][0]["content"]
    print("Agent Output 3:\n", final_ans_3)
    assert "Loyalty/Promo Discounts" in final_ans_3

    print("\n==================================================")
    print(" MEMORY SUITE SUCCESS! All memory deliverables verified.")
    print("==================================================")

if __name__ == "__main__":
    verify_memory_integration()
