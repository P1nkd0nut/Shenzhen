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

def test_suite():
    print("==================================================")
    print(" RUNNING SYSTEM VERIFICATION SUITE")
    print("==================================================")

    # 1. Health check
    print("\n--- 1. Verification: Health Check ---")
    health = get_json("/api/health")
    print("Health:", health)
    assert health["status"] == "healthy"

    # 2. Tool schema registry
    print("\n--- 2. Verification: Tool Schema Registry ---")
    tools = get_json("/api/tools")["tools"]
    print(f"Registered {len(tools)} tools: {[t['name'] for t in tools]}")
    assert len(tools) >= 2

    # 3. Direct Tool Call Demo (Deliverable 2)
    print("\n--- 3. Verification: Direct Tool Execution Sandbox ---")
    tool_args = {"product_id": "P101"}
    call_result = post_json("/api/run-tool", {"tool_name": "query_inventory", "arguments": tool_args})
    print("Direct Tool Call Result:", call_result)
    assert call_result["status"] == "success"
    assert call_result["result"]["product_id"] == "P101"

    # 4. Standard ReAct Loop (Deliverable 1)
    print("\n--- 4. Verification: Streamed ReAct Chat (Success Case) ---")
    steps = stream_chat("Check if product P101 is in stock and calculate a quote for customer C1001 with DISCOUNT10")
    assert any(s["type"] == "thought" for s in steps)
    assert any(s["type"] == "action" and s["tool"] == "query_inventory" for s in steps)
    assert any(s["type"] == "action" and s["tool"] == "calculate_quote" for s in steps)
    assert any(s["type"] == "final_answer" for s in steps)

    # 5. Error Handling: Timeout & Auto-Retry (Deliverable 3)
    print("\n--- 5. Verification: Timeout Self-Correction Safeguard ---")
    # Toggle timeout error on
    post_json("/api/chaos/toggle", {"tool_name": "query_inventory", "error_type": "timeout"})
    print("Chaos check (query_inventory errors):", get_json("/api/chaos/status"))
    
    # Run chat query triggers retry
    steps = stream_chat("Test database error retry on P101 stock query")
    
    # Verify timeout was caught and retried
    exceptions = [s for s in steps if s.get("status") == "exception"]
    print(f"Exceptions caught during run: {len(exceptions)}")
    assert len(exceptions) > 0
    assert any("TimeoutError" in s.get("content", "") for s in exceptions)
    
    # Confirm it ended successfully because of self-correction retry
    assert any(s["type"] == "final_answer" for s in steps)
    assert get_json("/api/chaos/status")["active_errors"]["query_inventory"] is None
    print("Self-Correction: Timeout successfully auto-healed on retry!")

    # 6. Error Handling: Security Escalation Block (Deliverable 3)
    print("\n--- 6. Verification: Safety Permission Halt Safeguard ---")
    # Toggle PII auth error
    post_json("/api/chaos/toggle", {"tool_name": "get_customer_history", "error_type": "auth_error"})
    
    # Run chat query triggers permission block
    steps = stream_chat("Check customer C1002 profile history and verify segment code")
    
    # Verify permission exception caught
    exceptions = [s for s in steps if s.get("status") == "exception"]
    assert len(exceptions) > 0
    assert any("PermissionError" in s.get("content", "") for s in exceptions)
    
    # Verify final message is a security warning halt, not a successful result
    final_ans = [s for s in steps if s["type"] == "final_answer"][0]
    print("Final Response:", final_ans["content"])
    assert "Security Alert" in final_ans["content"]
    
    # Clear errors
    post_json("/api/chaos/toggle", {"tool_name": "get_customer_history", "error_type": None})
    
    print("\n==================================================")
    print(" ALL TESTS PASSED SUCCESSFULLY! Core deliverables verified.")
    print("==================================================")

if __name__ == "__main__":
    test_suite()
