def to_number(s: str) -> float:
    s = s.strip().replace('–', '-')  # just in case of en-dash
    if '-' in s:
        a, b = s.split('-', 1)
        low = float(a)
        high = float(b)
        if low > high:
            low, high = high, low
        return (low + high) / 2.0
    else:
        return float(s)

def mean(nums):
    return sum(nums) / len(nums)

def bucket(avg: float) -> str:
    # Half-open intervals except the last one
    if 12 <= avg < 14:
        return "12–13"
    if 14 <= avg < 16:
        return "14–15"
    if 16 <= avg < 18:
        return "16–17"
    if 18 <= avg < 20:
        return "18–19"
    return "Outside range"

def categorize_three(r1: str, r2: str, r3: str):
    mids = [to_number(r1), to_number(r2), to_number(r3)]
    avg = mean(mids)
    return avg, bucket(avg)

# --- tiny demo ---
if __name__ == "__main__":
    examples = [
        ("10-18", "14", "12-17"),
        ("9-14", "16.19", "8-17"),
        ("8-18", "17.5", "12-17"),
        ("5-12", "16.5", "8-17"),
        ("9-18", "16.51", "12-17"),
        ("15-18", "17.33", "12-17"),
        ("5-17", "14", "10-17"),
        ("11-16", "13", "14-17"),
        ("12-15", "19", "14-17"),
        ("8-18", "16", "14-17"),
    ]
    for a, b, c in examples:
        avg, cat = categorize_three(a, b, c)
        print(f"{a}, {b}, {c} -> mean={avg:.2f} → {cat}")