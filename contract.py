
import json

EXTRACTION_CONTRACT = {
    "reasoning": "string",
    "customer_name": "string or null",
    "product": "string or null",
    "issue_type": ["billing", "technical", "cancellation", "other"],
    "urgency": ["urgent", "normal", "low"],
    "refund_requested": "boolean",
    "amount_inr": "number or null"
}

def clean_for_prompt(text):
    return " ".join(text.replace("!", "").split())

def build_prompt(text, feedback=""):
    prompt = "Write only valid JSON following this contract.\n" + json.dumps(EXTRACTION_CONTRACT, indent=2) + "\n"
    if feedback:
        prompt += "Your previous response was invalid: " + feedback + "\n"
    prompt += "MESSAGE: " + clean_for_prompt(text)
    return prompt

def parse(raw):
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}")
    if not isinstance(result, dict):
        raise ValueError("Response must be a JSON object")
    return result

def check(result):
    problems = []

    for key in EXTRACTION_CONTRACT:
        if key not in result:
            problems.append(f"Missing key: {key}")

    if problems:
        return problems

    if not isinstance(result["reasoning"], str):
        problems.append("reasoning must be a string")

    if result["customer_name"] is not None and not isinstance(result["customer_name"], str):
        problems.append("customer_name must be a string or null")

    if result["product"] is not None and not isinstance(result["product"], str):
        problems.append("product must be a string or null")

    if result["issue_type"] not in EXTRACTION_CONTRACT["issue_type"]:
        problems.append("Invalid issue_type")

    if result["urgency"] not in EXTRACTION_CONTRACT["urgency"]:
        problems.append("Invalid urgency")

    if not isinstance(result["refund_requested"], bool):
        problems.append("refund_requested must be boolean")

    amount = result["amount_inr"]
    if amount is not None and (
        isinstance(amount, bool) or not isinstance(amount, (int, float))
    ):
        problems.append("amount_inr must be a number or null")

    return problems
