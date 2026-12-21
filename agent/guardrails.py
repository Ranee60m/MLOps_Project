"""Input checks run during validation, before either network call."""


def check_question(value: str) -> str:
    clean = value.strip()
    if not clean:
        raise ValueError("A question is required")
    return clean
