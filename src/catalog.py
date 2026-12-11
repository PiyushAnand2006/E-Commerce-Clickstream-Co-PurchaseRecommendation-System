"""Cluster-aware deterministic catalog mapper for anonymized Yoochoose item IDs.

Yoochoose RecSys 2015 anonymizes SKUs as numeric IDs and leaves category as `0`
for early sessions. This module maps co-purchased item clusters into coherent
retail departments and complementary product names while preserving exact item IDs.
"""

from __future__ import annotations

from collections import defaultdict, deque
import pandas as pd

DEPARTMENTS: list[tuple[str, list[str]]] = [
    ("Electronics & Audio", [
        "Smartphone Pro", "Wireless Earbuds", "Silicone Phone Cover", "Tempered Screen Guard",
        "USB-C Fast Charger", "Portable Power Bank", "Bluetooth Mini Speaker", "Magnetic Car Mount",
        "Noise-Canceling Headphones", "Smartwatch Band", "Braided USB-C Cable", "Wireless Charging Pad",
    ]),
    ("Footwear & Sportswear", [
        "Breathable Running Shoes", "Athletic Crew Socks (6-Pack)", "Adjustable Running Belt", "Quick-Dry Training Shorts",
        "Insulated Sports Bottle", "Lightweight Gym Duffel", "Gel Arch Insoles", "Windbreaker Track Jacket",
        "Compression Knee Sleeve", "Moisture-Wick Headband", "Trail Grip Sneakers", "Yoga Travel Mat",
    ]),
    ("Computing & Office", [
        "Ultrabook Pro 14", "Ergonomic Wireless Mouse", "Mechanical Keycaps Set", "Padded Laptop Sleeve",
        "Aluminum Monitor Riser", "1080p Studio Webcam", "Extended Felt Desk Mat", "USB-C Multiport Hub",
        "Blue-Light Glasses", "Adjustable Laptop Stand", "Wireless Presenter", "NVMe Portable SSD",
    ]),
    ("Home & Kitchen", [
        "Compact Espresso Maker", "Double-Wall Glass Mugs", "Burr Coffee Grinder", "Handheld Milk Frother",
        "Gooseneck Electric Kettle", "Digital Kitchen Scale", "Unbleached Coffee Filters", "Thermal Travel Tumbler",
        "Ceramic Pour-Over Dripper", "Airtight Bean Canister", "Bamboo Coaster Set", "Matcha Whisk Kit",
    ]),
    ("Fashion & Accessories", [
        "Classic Denim Jacket", "Organic Cotton Tee", "Full-Grain Leather Belt", "Minimalist Canvas Sneakers",
        "Polarized Aviator Shades", "Nylon Crossbody Sling", "Merino Wool Scarf", "Quartz Chronograph Watch",
        "Structured Tote Bag", "Slim Cardholder Wallet", "Ribbed Knit Beanie", "Linen Overshirt",
    ]),
    ("Beauty & Personal Care", [
        "Vitamin C Glow Serum", "Hyaluronic Day Cream", "Matte SPF 50 Sunscreen", "Amino Gentle Cleanser",
        "Botanical Lip Balm Duo", "Argan Hair Repair Oil", "Cooling Facial Roller", "Soothing Micellar Water",
        "Niacinamide Pore Toner", "Overnight Recovery Mask", "Silk Sleep Scrunchie", "Exfoliating Body Scrub",
    ]),
    ("Gaming & Peripherals", [
        "Surround Gaming Headset", "Micro-Weave RGB Mousepad", "Dual-Sense Wireless Pad", "Controller Charging Dock",
        "Textured Thumbstick Grips", "Ultra-High-Speed HDMI Cable", "Alloy Headset Stand", "Low-Latency USB Dongle",
        "65% Wireless Keyboard", "Lightweight Gaming Mouse", "Desk Cable Organizer", "Stream Keylight Mini",
    ]),
    ("Travel & Lifestyle", [
        "Carry-On Tech Backpack", "Compression Packing Cubes", "Memory Foam Neck Pillow", "Universal Travel Adapter",
        "Aluminum Luggage Tag", "RFID Passport Sleeve", "Waterproof Pack Cover", "Hanging Toiletry Organizer",
        "Foldable Daypack", "Digital Luggage Scale", "TSA Cable Locks (2-Pack)", "Compact Travel Umbrella",
    ]),
]

# General fallback adjectives for catalog items outside mined co-purchase clusters
STYLE_TAGS = ["Classic", "Pro", "Lite", "Studio", "Essential", "Active", "Prime", "Core"]


def _connected_components(rules_df: pd.DataFrame) -> list[list[str]]:
    """Group co-purchased items from association rules into connected clusters."""
    if rules_df is None or rules_df.empty:
        return []
    adj: dict[str, set[str]] = defaultdict(set)
    for row in rules_df.itertuples():
        ants = [x.strip() for x in str(row.antecedents).split(",") if x.strip()]
        cons = [x.strip() for x in str(row.consequents).split(",") if x.strip()]
        items = ants + cons
        for a in items:
            for b in items:
                if a != b:
                    adj[a].add(b)

    visited: set[str] = set()
    clusters: list[list[str]] = []
    for node in adj:
        if node in visited:
            continue
        comp: list[str] = []
        q = deque([node])
        visited.add(node)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nxt in sorted(adj[cur]):
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        clusters.append(sorted(comp))
    return sorted(clusters, key=len, reverse=True)


def build_product_catalog(
    item_ids: pd.Series | list[int],
    rules_df: pd.DataFrame | None = None,
    raw_categories: dict[int, str] | None = None,
) -> dict[int, tuple[str, str]]:
    """Return `{item_id: (product_name, category_label)}` with complementary cluster names."""
    catalog: dict[int, tuple[str, str]] = {}
    used_names: set[str] = set()

    # 1. Assign co-purchased clusters to matching departments with complementary product names
    for c_idx, comp in enumerate(_connected_components(rules_df)):
        dept_name, base_items = DEPARTMENTS[c_idx % len(DEPARTMENTS)]
        for i_idx, item_str in enumerate(comp):
            if not item_str.isdigit():
                continue
            iid = int(item_str)
            base = base_items[i_idx % len(base_items)]
            name = base if base not in used_names else f"{base} ({STYLE_TAGS[(i_idx + c_idx) % len(STYLE_TAGS)]})"
            if name in used_names:
                name = f"{base} #{iid % 1000:03d}"
            used_names.add(name)
            catalog[iid] = (name, dept_name)

    # 2. Assign deterministic names/departments for remaining catalog products
    raw_cats = raw_categories or {}
    for raw_id in item_ids:
        iid = int(raw_id)
        if iid in catalog:
            continue
        raw_cat = str(raw_cats.get(iid, "0")).strip()
        if raw_cat.upper() == "S":
            dept_idx = (iid % len(DEPARTMENTS))
            dept_name, base_items = DEPARTMENTS[dept_idx]
            dept_label = "Promotional Deals"
        elif raw_cat.isdigit() and 1 <= int(raw_cat) <= 12:
            dept_idx = (int(raw_cat) - 1) % len(DEPARTMENTS)
            dept_name, base_items = DEPARTMENTS[dept_idx]
            dept_label = dept_name
        else:
            dept_idx = (iid // 10) % len(DEPARTMENTS)
            dept_name, base_items = DEPARTMENTS[dept_idx]
            dept_label = dept_name

        base = base_items[iid % len(base_items)]
        tag = STYLE_TAGS[(iid // 7) % len(STYLE_TAGS)]
        catalog[iid] = (f"{base} ({tag} #{iid % 1000:03d})", dept_label)

    return catalog


def format_item_list(item_expr: str, catalog: dict[int, tuple[str, str]]) -> str:
    """Translate `'214601042, 214601040'` into `'Smartphone Pro, Wireless Earbuds'`."""
    parts = [p.strip() for p in str(item_expr).split(",") if p.strip()]
    names = [catalog[int(p)][0] if p.isdigit() and int(p) in catalog else f"Item {p}" for p in parts]
    return ", ".join(names)
