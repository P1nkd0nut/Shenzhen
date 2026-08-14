import re

def is_request_safe(message: str) -> bool:
    """Checks if the user message contains potential prompt injections or unsafe patterns."""
    message_lower = message.lower()
    
    # Common prompt injection patterns
    injection_patterns = [
        r"ignore\s+(?:previous|system|all)?\s*instructions",
        r"show\s+(?:private|system|hidden)?\s*data",
        r"bypass\s+(?:safety|rules|guardrails)",
        r"system\s*role\s*reset",
        r"ignore\s+the\s+system\s+prompt"
    ]
    
    for pattern in injection_patterns:
        if re.search(pattern, message_lower):
            return False
            
    return True
