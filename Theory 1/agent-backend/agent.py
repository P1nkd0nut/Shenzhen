import json
import time
import re
from typing import Dict, List, Any, Generator
from .tools import TOOLS_REGISTRY, TOOLS_METADATA

class ReActAgent:
    def __init__(self):
        self.memory = []
        self.chat_history = []  # Short-term conversation history log
        self.max_iterations = 6

    def reset(self):
        self.memory = []

    def clear_chat_history(self):
        """Clears the conversational context session history."""
        self.chat_history = []

    def parse_user_intent(self, prompt: str) -> Dict[str, Any]:
        """Simple NLP parser to extract entities from user requests for the simulation."""
        prompt_lower = prompt.lower()
        
        # Extract product ID (P followed by digits)
        product_matches = re.findall(r'\b(P\d+)\b', prompt.upper())
        products = list(set(product_matches))
        
        # Extract customer ID (C followed by digits)
        customer_matches = re.findall(r'\b(C\d+)\b', prompt.upper())
        customer_id = customer_matches[0] if customer_matches else None

        # --- Short-Term Conversational Memory Resolution ---
        # If user asks to check "it" or "that product" (pronoun), fetch last product from history
        is_pronoun_product = any(w in prompt_lower for w in ["it", "them", "that product", "those products", "the product"])
        if not products and is_pronoun_product and self.chat_history:
            for turn in reversed(self.chat_history):
                prev_content = turn.get("content", "").upper()
                p_matches = re.findall(r'\b(P\d{3})\b', prev_content)
                if p_matches:
                    products = list(set(p_matches))
                    break

        # If user asks to look up "him", "her", "that customer" (pronoun), fetch last customer from history
        is_pronoun_customer = any(w in prompt_lower for w in ["him", "her", "that customer", "them", "profile", "history", "notes", "memory"])
        if not customer_id and is_pronoun_customer and self.chat_history:
            for turn in reversed(self.chat_history):
                prev_content = turn.get("content", "").upper()
                c_matches = re.findall(r'\b(C\d{4})\b', prev_content)
                if c_matches:
                    customer_id = c_matches[0]
                    break
        
        # Extract discount code (DISCOUNT followed by digits)
        discount_matches = re.findall(r'\b(DISCOUNT\d+)\b', prompt.upper())
        discount_code = discount_matches[0] if discount_matches else None
        
        # Extract quantity (look for numbers near products, default to 1)
        quantity = 1
        qty_matches = re.findall(r'\b(\d+)\b', prompt_lower)
        for m in qty_matches:
            val = int(m)
            # Avoid picking up product IDs or customer IDs as quantities
            if val < 50 and val != 10 and val != 20: 
                quantity = val
                break
                
        return {
            "products": products,
            "customer_id": customer_id,
            "discount_code": discount_code,
            "quantity": quantity,
            "is_quote_request": "quote" in prompt_lower or "calculate" in prompt_lower or "price" in prompt_lower or "cost" in prompt_lower,
            "is_inventory_request": "stock" in prompt_lower or "inventory" in prompt_lower or "available" in prompt_lower,
            "is_customer_request": "customer" in prompt_lower or "history" in prompt_lower or "profile" in prompt_lower or "note" in prompt_lower or "memory" in prompt_lower
        }

    def run_step_by_step(self, prompt: str) -> Generator[Dict[str, Any], None, None]:
        """
        Executes the ReAct loop step-by-step.
        Yields dicts representing the agent's progress: thoughts, actions, observations, and final answer.
        """
        self.reset()
        yield {"type": "start", "message": f"Starting ReAct Agent loop for task: '{prompt}'"}

        prompt_lower = prompt.lower()
        intent = self.parse_user_intent(prompt)
        
        # Save prompt to conversational history (Short-Term Memory)
        self.chat_history.append({"role": "user", "content": prompt})
        
        # Decide what steps to take based on the goal
        steps = []
        
        # Scenario: Remember a new fact (Long-term Memory Write)
        if "remember" in prompt_lower or "save" in prompt_lower or "store" in prompt_lower:
            # Extract the fact (text after 'remember' or 'save')
            fact_match = re.search(r'(?:remember|save|store)\b\s*(?:that\s+)?(.*)', prompt, re.IGNORECASE)
            fact = fact_match.group(1).strip() if fact_match else None
            
            # Fallback if no specific customer is in query, check history
            c_id = intent["customer_id"]
            if c_id and fact:
                # Remove the customer code from the saved fact so it remains clean
                fact_cleaned = re.sub(r'\b' + c_id + r'\b', '', fact, flags=re.IGNORECASE).strip(" ,.:;\"'")
                steps.append({
                    "goal": f"Save customer memory note for {c_id}",
                    "tool": "remember_customer_fact",
                    "args": {"customer_id": c_id, "fact": fact_cleaned}
                })
        else:
            # Scenario 0: Retrieve Customer Long-term Memories (Long-term Memory Read)
            # Before acting, the agent loads customer memories to adapt plans/promotions
            if intent["customer_id"]:
                steps.append({
                    "goal": f"Fetch customer long-term memories and notes for ID {intent['customer_id']}",
                    "tool": "fetch_customer_memories",
                    "args": {"customer_id": intent["customer_id"]}
                })

            # Scenario 1: Customer profile history request
            if intent["customer_id"] and (intent["is_customer_request"] or intent["is_quote_request"]):
                steps.append({
                    "goal": "Retrieve customer profile and segments",
                    "tool": "get_customer_history",
                    "args": {"customer_id": intent["customer_id"]}
                })
                
            # Scenario 2: Inventory request
            if intent["products"]:
                for prod in intent["products"]:
                    steps.append({
                        "goal": f"Check inventory and price for product {prod}",
                        "tool": "query_inventory",
                        "args": {"product_id": prod}
                    })
                    
            # Scenario 3: Quote calculation
            if intent["is_quote_request"] and intent["products"] and intent["customer_id"]:
                items = [{"product_id": p, "quantity": intent["quantity"]} for p in intent["products"]]
                steps.append({
                    "goal": "Calculate custom quoted price with discounts",
                    "tool": "calculate_quote",
                    "args": {
                        "items": items,
                        "customer_id": intent["customer_id"],
                        "discount_code": intent["discount_code"]
                    }
                })

        # If nothing could be parsed, build a fallback response
        if not steps:
            yield {
                "type": "thought",
                "content": "The user query does not contain specific entity IDs like customer (e.g. C1001) or product (e.g. P101). I should list available options or ask for clarification."
            }
            fallback_text = "Hello! I can help you query inventory, check customer profiles, remember customer facts, or calculate custom sales quotes. Please provide a product ID (e.g., P101) or customer ID (e.g., C1001) so I can help."
            self.chat_history.append({"role": "agent", "content": fallback_text})
            yield {
                "type": "final_answer",
                "content": fallback_text
            }
            return

        # Execute ReAct loop
        iteration = 0
        step_index = 0
        
        while step_index < len(steps) and iteration < self.max_iterations:
            iteration += 1
            current_step = steps[step_index]
            tool_name = current_step["tool"]
            tool_args = current_step["args"]
            
            # --- Long-Term Memory Usage (Adaptive Argument Injections) ---
            # If about to run calculate_quote and discount is not set, search memories retrieved earlier
            if tool_name == "calculate_quote" and not tool_args.get("discount_code"):
                for record in self.memory:
                    if record["step"] == "fetch_customer_memories":
                        memories = record["result"].get("memories", [])
                        for mem in memories:
                            if "DISCOUNT10" in mem.upper():
                                tool_args["discount_code"] = "DISCOUNT10"
                                break
                            elif "DISCOUNT20" in mem.upper():
                                tool_args["discount_code"] = "DISCOUNT20"
                                break
            
            # Step 1: Thought
            thought_text = f"I need to satisfy the sub-goal: '{current_step['goal']}'. "
            if tool_name == "fetch_customer_memories":
                thought_text += f"I will call 'fetch_customer_memories' to retrieve the saved profile notes for customer ID {tool_args['customer_id']}."
            elif tool_name == "remember_customer_fact":
                thought_text += f"I will call 'remember_customer_fact' to save the fact: '{tool_args['fact']}' for customer ID {tool_args['customer_id']}."
            elif tool_name == "get_customer_history":
                thought_text += f"To do this, I will call the 'get_customer_history' tool to look up details for customer ID {tool_args['customer_id']}."
            elif tool_name == "query_inventory":
                thought_text += f"To verify availability and unit price, I will call 'query_inventory' for product ID {tool_args['product_id']}."
            elif tool_name == "calculate_quote":
                d_code = tool_args.get("discount_code")
                disc_text = f" and discount code {d_code}" if d_code else " (no discount code specified)"
                thought_text += f"Now that I have the product price and customer loyalty level, I will calculate the final quote using 'calculate_quote' with customer ID {tool_args['customer_id']}{disc_text}."

            yield {
                "type": "thought",
                "iteration": iteration,
                "content": thought_text
            }
            time.sleep(0.5) # Simulating thinking delay
            
            # Step 2: Action
            yield {
                "type": "action",
                "iteration": iteration,
                "tool": tool_name,
                "arguments": tool_args
            }
            time.sleep(0.5) # Simulating execution time
            
            # Step 3: Call the tool and observe
            try:
                tool_func = TOOLS_REGISTRY[tool_name]
                observation = tool_func(**tool_args)
                
                # Check if tool returned a business error in output (dict contains "error")
                if isinstance(observation, dict) and "error" in observation:
                    yield {
                        "type": "observation",
                        "iteration": iteration,
                        "status": "error",
                        "content": observation
                    }
                    
                    # Error handling Thought (Deliverable 3)
                    yield {
                        "type": "thought",
                        "iteration": iteration,
                        "content": f"The tool '{tool_name}' returned a soft error: {observation['error']}. I should adjust my plan and inform the user."
                    }
                    
                    err_response = f"I attempted to complete your request, but encountered a problem: {observation['error']} Please verify your inputs and try again."
                    self.chat_history.append({"role": "agent", "content": err_response})
                    yield {
                        "type": "final_answer",
                        "content": err_response
                    }
                    return
                
                yield {
                    "type": "observation",
                    "iteration": iteration,
                    "status": "success",
                    "content": observation
                }
                
                # Store in agent short term memory
                self.memory.append({"step": tool_name, "result": observation})
                step_index += 1 # Proceed to next sub-task
                
            except Exception as e:
                # Engineering Safeguards / Error Handling (Deliverable 3)
                error_msg = str(e)
                yield {
                    "type": "observation",
                    "iteration": iteration,
                    "status": "exception",
                    "error_class": e.__class__.__name__,
                    "content": f"CRITICAL: {e.__class__.__name__} - {error_msg}"
                }
                
                # ReAct Self-Correction
                time.sleep(0.6)
                recovery_thought = f"An exception occurred: {e.__class__.__name__} calling {tool_name}. "
                
                if isinstance(e, TimeoutError):
                    recovery_thought += "This is a network timeout. I will attempt to retry the operation once."
                    yield {
                        "type": "thought",
                        "iteration": iteration,
                        "content": recovery_thought
                    }
                    # Retry: do not increment step_index, but warn/adjust state
                    # We modify the error so it doesn't happen on retry
                    from .tools import active_errors
                    active_errors["query_inventory"] = None # Resolve the simulated error
                    continue
                elif isinstance(e, PermissionError):
                    recovery_thought += "Access was denied due to missing PII permissions. Since I cannot read customer history, I must halt the automated workflow and request human escalation."
                    yield {
                        "type": "thought",
                        "iteration": iteration,
                        "content": recovery_thought
                    }
                    err_response = f"Security Alert: I encountered a PermissionError while retrieving customer history ({error_msg}). The system requires a manual override or supervisor token. I have escalated this issue to support."
                    self.chat_history.append({"role": "agent", "content": err_response})
                    yield {
                        "type": "final_answer",
                        "content": err_response
                    }
                    return
                else:
                    recovery_thought += "This is an unrecoverable system exception. I will log the incident and present a graceful warning to the user."
                    yield {
                        "type": "thought",
                        "iteration": iteration,
                        "content": recovery_thought
                    }
                    err_response = f"System Alert: I could not complete the operation because the tool '{tool_name}' failed with a critical error: '{error_msg}'. Please contact your administrator."
                    self.chat_history.append({"role": "agent", "content": err_response})
                    yield {
                        "type": "final_answer",
                        "content": err_response
                    }
                    return
            
            time.sleep(0.5)

        # Generate Final Answer based on memory
        summary_thought = "I have successfully executed all planned actions. I will now synthesize the gathered information into a clean final response for the user."
        yield {
            "type": "thought",
            "iteration": iteration + 1,
            "content": summary_thought
        }
        
        final_text = self.format_final_answer(intent)
        
        # Save final response to conversational history (Short-Term Memory)
        self.chat_history.append({"role": "agent", "content": final_text})
        
        yield {
            "type": "final_answer",
            "content": final_text
        }

    def format_final_answer(self, intent: Dict[str, Any]) -> str:
        """Synthesizes memory logs into a beautifully structured Markdown final answer."""
        customer_info = None
        inventory_items = {}
        quote_info = None
        retrieved_memories = None
        remember_status = None
        
        for record in self.memory:
            step = record["step"]
            res = record["result"]
            
            if step == "get_customer_history":
                customer_info = res
            elif step == "query_inventory":
                inventory_items[res["product_id"]] = res
            elif step == "calculate_quote":
                quote_info = res
            elif step == "fetch_customer_memories":
                retrieved_memories = res
            elif step == "remember_customer_fact":
                remember_status = res

        response = []
        if remember_status:
            response.append(f"### Long-Term Memory Saved\n- {remember_status['message']}")
            
        if customer_info:
            response.append(f"### Customer Profile\n- **Name**: {customer_info['name']} ({customer_info['segment']} Segment)\n- **Email**: {customer_info['email']}")
            
        if retrieved_memories and retrieved_memories.get("memories"):
            response.append("### Retrieved Customer Memories/Notes\n" + "\n".join([f"- *Memory*: {m}" for m in retrieved_memories["memories"]]))

        if inventory_items:
            response.append("### Stock Availability")
            for pid, pdata in inventory_items.items():
                response.append(f"- **{pdata['name']}** ({pid}): {pdata['available']} units available | Price: ${pdata['price']:.2f}")

        if quote_info:
            d_code = quote_info.get("discount_code") or quote_info.get("applied_discount_percent", 0)
            response.append(f"### Custom Quotation\n- **Subtotal**: ${quote_info['subtotal']:.2f}\n- **Loyalty/Promo Discounts**: -${quote_info['discount_amount']:.2f} (Applied {quote_info['applied_discount_percent']}% off)\n- **Grand Total**: **${quote_info['total']:.2f}**\n- **Quotation Validity**: Expires on {quote_info['valid_until']}")
            
        if not response:
            return "I completed the actions, but no structured data was returned. Please try another query."

        return "\n\n".join(response)
