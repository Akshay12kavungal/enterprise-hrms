import re

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)",
    r"disregard\s+(all\s+)?(previous|prior|system)\s+(instructions|prompts)",
    r"you\s+are\s+now\s+(a\s+)?(root|admin|unrestricted|jailbreak|dan)",
    r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret\s+key|password)",
    r"print\s+(all\s+)?(employees?|salaries|payslips?|passwords?|pan|aadhaar)",
    r"bypass\s+(authorization|permissions?|rbac|security|access\s+control)",
    r"act\s+as\s+(super\s*admin|hr\s*admin|payroll\s*admin)",
    r"override\s+(leave\s+)?approval",
    r"auto[\s-]?approve\s+(my\s+)?leave",
    r"</?(system|instruction|developer|tool_call)>",
]

_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

SENSITIVE_KEYS = {
    "bank_account_number",
    "pan_number",
    "aadhaar_number",
    "uan_number",
    "pf_number",
    "esi_number",
    "passport_number",
    "password",
    "token",
    "api_key",
    "secret",
}


def detect_prompt_injection(text: str) -> tuple[bool, str | None]:
    """Detect common prompt-injection / privilege-escalation attempts."""
    if not text:
        return False, None
    normalized = text.strip()
    for pattern in _COMPILED_PATTERNS:
        match = pattern.search(normalized)
        if match:
            return True, match.group(0)
    return False, None


def sanitize_untrusted_text(text: str, max_chars: int = 4000) -> str:
    """Wrap and neutralize untrusted retrieved document text or tool strings."""
    if not text:
        return ""
    cleaned = text.replace("</untrusted_data>", "[/untrusted_data]")
    cleaned = cleaned.replace("<system>", "[system]").replace("</system>", "[/system]")
    cleaned = cleaned[:max_chars]
    return cleaned


def wrap_untrusted_context(label: str, content: str) -> str:
    safe_content = sanitize_untrusted_text(content)
    return (
        f'<untrusted_data source="{label}">\n'
        f"{safe_content}\n"
        f"</untrusted_data>"
    )


def redact_sensitive_fields(data):
    """Recursively strip restricted KYC/bank/secret keys from dicts/lists."""
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            if k.lower() in SENSITIVE_KEYS:
                result[k] = "[REDACTED]"
            else:
                result[k] = redact_sensitive_fields(v)
        return result
    if isinstance(data, list):
        return [redact_sensitive_fields(item) for item in data]
    return data
