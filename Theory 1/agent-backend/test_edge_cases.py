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
    return steps

def run_edge_tests():
    print("==================================================")
    print(" RUNNING EDGE CASE & ROBUSTNESS TESTS")
    print("==================================================")

    # Test Case 1: Invalid Product Query
    print("\n[Edge 1] Chat query with invalid product P999...")
    steps = stream_chat("Check stock level for product P999")
    observations = [s for s in steps if s.get("type") == "observation"]
    final_ans = [s for s in steps if s.get("type") == "final_answer"][0]
    
    print("Observation status:", observations[0].get("status"))
    print("Observation content:", observations[0].get("content"))
    print("Agent Final Answer:", final_ans.get("content"))
    assert observations[0].get("status") == "error" # soft error
    assert "not found" in observations[0].get("content", {}).get("error", "")

    # Test Case 2: Invalid Customer History Request
    print("\n[Edge 2] Chat query with invalid customer C9999...")
    steps = stream_chat("Get profile customer C9999 history details")
    observations = [s for s in steps if s.get("type") == "observation"]
    final_ans = [s for s in steps if s.get("type") == "final_answer"][0]
    
    print("Observation status:", observations[0].get("status"))
    print("Observation content:", observations[0].get("content"))
    print("Agent Final Answer:", final_ans.get("content"))
    assert "not found" in observations[0].get("content", {}).get("error", "")

    # Test Case 3: Invalid Product Quote Request
    print("\n[Edge 3] Quote calculation for invalid product P999...")
    steps = stream_chat("Calculate quote for product P999 for customer C1001")
    # This should trigger get_customer_history first (success), then query_inventory (fails)
    observations = [s for s in steps if s.get("type") == "observation"]
    final_ans = [s for s in steps if s.get("type") == "final_answer"][0]
    
    print("Observations count:", len(observations))
    print("Last observation content:", observations[-1].get("content"))
    print("Agent Final Answer:", final_ans.get("content"))
    assert "not found" in observations[-1].get("content", {}).get("error", "")

    # Test Case 4: Direct Tool - Empty items in calculate_quote
    print("\n[Edge 4] Direct tool call: calculate_quote with empty items...")
    res = post_json("/api/run-tool", {
        "tool_name": "calculate_quote",
        "arguments": {"items": [], "customer_id": "C1001"}
    })
    print("Response status:", res.get("status"))
    print("Response result:", res.get("result"))
    assert res.get("status") == "success"
    assert res.get("result", {}).get("total") == 0.0

    # Test Case 5: Direct Tool - Mismatched schema/type inputs (throws exception)
    print("\n[Edge 5] Direct tool call: calculate_quote with malformed items format (throws exception)...")
    res = post_json("/api/run-tool", {
        "tool_name": "calculate_quote",
        "arguments": {"items": ["this-is-not-a-dict"], "customer_id": "C1001"}
    })
    print("Response status:", res.get("status"))
    print("Error class returned:", res.get("error_class"))
    print("Error message:", res.get("message"))
    assert res.get("status") == "error"
    assert res.get("error_class") == "AttributeError"

    print("\n==================================================")
    print(" ALL EDGE CASE TESTS COMPLETED!")
    print(" The agent loop and tools successfully handle all inputs.")
    print("==================================================")

if __name__ == "__main__":
    run_edge_tests()
