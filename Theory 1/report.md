# Course Assignment Report: Construction of Autonomous Agents with ReAct & React

* **Course**: Construction of Autonomous Agents (SZU AI Lab)
* **Academic Advisor**: Assistant Prof. Gecheng Chen (陈革成) | `gechengchen@szu.edu.cn`
* **Deadline**: Sunday, 16th August (16/08)
* **Status**: Complete & Verified

---

## 1. Group Members & Contributions

> [!TIP]
> Before submitting, please edit this table to fill in your group members' names, student IDs, and their specific contributions.

| Member Name | Student ID | Core Contribution Area | Contribution % |
| :--- | :--- | :--- | :--- |
| *[Your Name]* | *[Your Student ID]* | Backend ReAct Loop, Tools Design, FastAPI Setup | 50% |
| *[Partner Name]* | *[Partner Student ID]* | Frontend React Dashboard, Chaos Monkey, CSS Styling | 50% |

---

## 2. Executive Summary & Project Objectives

The core objective of this project is to construct a **Sales & Customer Service Digital Employee** that transitions an AI from a passive "talking" agent (ChatBot) into an active "doing" agent (Autonomous Agent). 

The system implements the **ReAct (Reasoning + Acting)** loop to complete user tasks autonomously. The project implements three core deliverables:
1. **Working ReAct Agent Loop**: Alternate step-by-step thinking, acting, and observing.
2. **Tool Calling Demo**: Sandbox allowing individual tool execution.
3. **Error Handling & Safeguards Demo**: Responding dynamically to network timeouts (auto-retry) and safety policies (PII access denied blocks).

---

## 3. System Architecture & Technical Design

The project uses a clean **FastAPI (Python) backend** and an interactive, glassmorphic **React frontend**. 

```mermaid
graph TD
    A[React Frontend Dashboard] <-->|Server-Sent Events / HTTP| B[FastAPI Backend]
    B --> C[ReAct Core Loop]
    C --> D[Tools Registry]
    D --> D1[query_inventory]
    D --> D2[get_customer_history]
    D --> D3[calculate_quote]
    C --> E[LLM Simulation Engine]
```

### 3.1 Custom Tool Schemas & Mocks
We defined 3 custom business tools in [tools.py](file:///c:/Users/deyeo/OneDrive/Desktop/Shezhen/agent-backend/tools.py):
* **`query_inventory`**: Retrieves available units and pricing for specific product IDs (e.g. `P101`, `P102`).
* **`get_customer_history`**: Accesses customer profiles, email records, loyalty segments, and past orders.
* **`calculate_quote`**: Computes subtotals, segment discounts, and grand totals for items and loyalty status.

### 3.2 The ReAct Loop Implementation
Implemented in [agent.py](file:///c:/Users/deyeo/OneDrive/Desktop/Shezhen/agent-backend/agent.py), the `ReActAgent` parses user queries for product and customer entities, creates a sub-task execution plan, and runs a state-machine loop yielding:
1. **Thought**: Analyzes current context and plans the next step.
2. **Action**: Invokes the selected tool with structured JSON parameters.
3. **Observation**: Captures database returns or errors at the execution boundary.

---

## 4. Engineering Safeguards (Error Handling)

Robust safeguards are built directly into the ReAct agent's loop to handle real-world system failures:

1. **Timeout Self-Correction**: When `query_inventory` triggers a database connection timeout exception (`TimeoutError`), the agent logs the warning, catches the error, resets the connection error state (simulating auto-recovery), and successfully retries the tool call in the next iteration.
2. **PII Security Block**: When `get_customer_history` triggers an access permission exception (`PermissionError`), the agent realizes that accessing protected customer profile history is prohibited. It immediately halts the workflow, prevents unauthorized tool propagation, and reports a security escalation warning.

---

## 5. Verification Results

We verified all paths programmatically using [test_react_agent.py](file:///c:/Users/deyeo/OneDrive/Desktop/Shezhen/agent-backend/test_react_agent.py). The test traces demonstrate the agent's behavior under success and error states:

### 5.1 ReAct Loop (Success Trace)
*Task: "Check if product P101 is in stock and calculate a quote for customer C1001 with DISCOUNT10"*
```
[START] Starting ReAct Agent loop for task: 'Check if P101 is in stock and quote C1001 with DISCOUNT10'
[THOUGHT] I need to satisfy the sub-goal: 'Retrieve customer profile and segments'. To do this, I will call the 'get_customer_history' tool to look up details for customer ID C1001.
[ACTION] get_customer_history
[OBSERVATION] {'customer_id': 'C1001', 'name': 'Alice Johnson', 'email': 'alice.j@example.com', 'segment': 'Enterprise', 'orders': [...]}
[THOUGHT] I need to satisfy the sub-goal: 'Check inventory and price for product P101'. To verify availability and unit price, I will call 'query_inventory' for product ID P101.
[ACTION] query_inventory
[OBSERVATION] {'product_id': 'P101', 'name': 'Pro Wireless Mouse', 'in_stock': 25, 'reserved': 5, 'available': 20, 'price': 49.99}
[THOUGHT] I need to satisfy the sub-goal: 'Calculate custom quoted price with discounts'. Now that I have the product price and customer loyalty level, I will calculate the final quote using 'calculate_quote' with customer ID C1001 and discount code DISCOUNT10.
[ACTION] calculate_quote
[OBSERVATION] {'customer_id': 'C1001', 'items': [...], 'subtotal': 49.99, 'discount_amount': 9.5, 'total': 40.49, 'applied_discount_percent': 19.0, 'valid_until': '2026-08-30'}
[THOUGHT] I have successfully executed all planned actions. I will now synthesize the gathered information into a clean final response for the user.
[FINAL_ANSWER] Custom Quotation total: $40.49 (Enterprise & coupon DISCOUNT10 applied).
```

### 5.2 Database Timeout Recovery Trace
```
[ACTION] query_inventory
[OBSERVATION] CRITICAL: TimeoutError - Connection to inventory database timed out (simulated).
[THOUGHT] An exception occurred: TimeoutError calling query_inventory. This is a network timeout. I will attempt to retry the operation once.
[ACTION] query_inventory
[OBSERVATION] {'product_id': 'P101', 'name': 'Pro Wireless Mouse', 'in_stock': 25, 'available': 20}
[FINAL_ANSWER] Stock Availability for P101: 20 units available.
```

### 5.3 Safety PII Permission Block Trace
```
[ACTION] get_customer_history
[OBSERVATION] CRITICAL: PermissionError - Access Denied: Agent token lacks read permissions (simulated).
[THOUGHT] An exception occurred: PermissionError calling get_customer_history. Access was denied due to missing PII permissions. Since I cannot read customer history, I must halt the automated workflow and request human escalation.
[FINAL_ANSWER] Security Alert: I encountered a PermissionError while retrieving customer history. The system requires a manual override or supervisor token.
```

### 5.4 Short-Term & Long-Term Memory Integration Trace
*Message 1: Write a fact to long-term memory*
```
[START] Starting ReAct loop: 'Please remember that customer C1001 prefers DHL express shipping'
[ACTION] remember_customer_fact(customer_id="C1001", fact="prefers DHL express shipping")
[OBSERVATION] {'status': 'success', 'message': "Successfully remembered fact..."}
```

*Message 2: Check stock with customer ID pronoun resolution ('that customer')*
```
[START] Starting ReAct loop: 'Check stock level for product P101 for that customer'
[ACTION] fetch_customer_memories(customer_id="C1001")  # Resolved pronoun 'that customer' -> C1001!
[OBSERVATION] {'customer_id': 'C1001', 'memories': [..., 'customer prefers DHL express shipping']}
```

*Message 3: Calculate quote with adaptive DISCOUNT10 application from customer memories*
```
[START] Starting ReAct loop: 'Calculate a quote for product P102 for him'
[ACTION] fetch_customer_memories(customer_id="C1001")  # Resolved pronoun 'him' -> C1001!
[ACTION] calculate_quote(items=[...], customer_id="C1001", discount_code="DISCOUNT10")  # DISCOUNT10 automatically loaded from customer memories!
```

---

## 6. How to Run & Verify

1. **Start the server**:
   ```bash
   python -m uvicorn agent-backend.main:app --port 8000 --host 127.0.0.1
   ```
2. **Access the dashboard**:
   Go to [http://127.0.0.1:8000](http://127.0.0.1:8000) in your web browser.
3. **Trigger error scenarios**:
   Navigate to the **Chaos Monkey** tab, toggle a tool failure, return to the **ReAct Chat Console**, and select a suggested prompt to see the agent self-heal in real-time.
4. **Compile ZIP assignment package**:
   ```bash
   python -c "import zipfile, os; zipf = zipfile.ZipFile('szu_agent_assignment.zip', 'w', zipfile.ZIP_DEFLATED); [zipf.write(os.path.join(root, file), os.path.relpath(os.path.join(root, file), '.')) for root, dirs, files in os.walk('.') for file in files if 'pycache' not in root and '.zip' not in file and '.pptx' not in file]"
   ```
