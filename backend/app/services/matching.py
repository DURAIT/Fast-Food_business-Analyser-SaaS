"""Match a shop's menu names to locality demand benchmarks."""


def norm(value: str) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def matches_benchmark(benchmark: str, menu_name: str) -> bool:
    n = norm(menu_name)
    if not n:
        return False
    if benchmark == "Chicken Biryani":
        return "biryani" in n and "chicken" in n
    if benchmark == "Chicken Fried Rice":
        return "friedrice" in n and "chicken" in n and "schezwan" not in n and "szechuan" not in n
    if benchmark == "Chicken 65":
        return "chicken65" in n or "65" in n and "chicken" in n
    if benchmark == "Chicken Noodles":
        return "noodle" in n and "chicken" in n
    if benchmark == "Chilli Chicken":
        return ("chilli" in n or "chili" in n) and "chicken" in n
    if benchmark == "Chicken Lollipop":
        return "lollipop" in n
    if benchmark == "Pepper Chicken":
        return "pepper" in n and "chicken" in n
    if benchmark == "Egg Kothu Parotta":
        return "kothu" in n or "parotta" in n and "egg" in n
    if benchmark == "Grill Chicken":
        return "grill" in n and "chicken" in n
    if benchmark == "Schezwan Chicken Fried Rice":
        return ("schezwan" in n or "szechuan" in n) and "chicken" in n
    return norm(benchmark) in n


def find_menu_match(benchmark: str, menu_names: list[str]) -> str | None:
    for name in menu_names:
        if matches_benchmark(benchmark, name):
            return name
    return None


def dish_named(dishes: list[str], *needles: str) -> str | None:
    wanted = [norm(n) for n in needles]
    for name in dishes:
        n = norm(name)
        if any(w in n for w in wanted):
            return name
    return None
