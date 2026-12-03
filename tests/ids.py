"""Readable IDs for fixture photos: P(1) is the fixture photo formerly called p01."""


def P(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"
