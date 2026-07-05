def parse_case(case_text: str) -> dict:
    return {
        "urgency_level": "medium",
        "red_flags": [],
        "safe_guidance": "Seek professional help if symptoms get worse.",
        "disclaimer": "Educational use only. Not medical advice."
    }

case = "A student feels dizzy after long lab work."
result = parse_case(case)
print(result)