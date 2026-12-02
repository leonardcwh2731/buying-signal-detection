"""Generate synthetic fixtures for the demo and tests.

Everything here is invented: names come from Faker with a fixed seed, companies are
fictional, and all domains end in example.com. Dates are relative to DEMO_TODAY so the
demo output is stable.

Each contact is built to exercise one rule (a fresh promotion, a stale stored job change,
a post that duplicates a job posting, news that does not fit a CFO, a noisy website
change, and so on).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

DEMO_TODAY = date(2026, 3, 16)
OUT = Path(__file__).resolve().parent.parent / "data" / "sample"

fake = Faker("en_US")
Faker.seed(2731)


def ago(days: int) -> str:
    return (DEMO_TODAY - timedelta(days=days)).isoformat()


def dom(company: str) -> str:
    slug = "".join(ch for ch in company.lower() if ch.isalnum())
    return f"{slug}.example.com"


COMPANIES = {
    "lumen": "Lumen Goods",
    "harbor": "Harbor & Pine",
    "copper": "Copperleaf Health",
    "bluefin": "Bluefin Apparel",
    "tallgrass": "Tallgrass Outdoor",
    "orchard": "Orchard Lane Studio",
    "quarry": "Quarry Point Logistics",
    "fernway": "Fernway Kitchens",
}

# (key, title, company key, tier, rank). c11 is a connector (a peer, not a buyer).
PEOPLE = [
    ("c01", "VP Marketing", "lumen", "A", 1),
    ("c02", "Chief Financial Officer", "lumen", "A", 2),
    ("c03", "Creative Director", "harbor", "A", 3),
    ("c04", "Brand Manager", "copper", "B", 4),
    ("c05", "Head of Growth", "bluefin", "B", 5),
    ("c06", "Director of Operations", "tallgrass", "B", 6),
    ("c07", "CEO", "orchard", "C", 7),
    ("c08", "Sales Director", "quarry", "C", 8),
    ("c09", "Product Marketing Manager", "bluefin", "C", 9),
    ("c10", "Marketing Director", "fernway", "C", 10),
    ("c11", "Brand Lead", "fernway", "C", 11),
    ("c12", "Account Director", "quarry", "D", None),  # unreachable: no rank
    ("c13", "Founder", "orchard", "E", None),  # do-not-contact
]


def contacts() -> list:
    out = []
    for key, title, co, tier, rank in PEOPLE:
        company = COMPANIES[co]
        # c03 moved: stored company is the old employer
        stored_company = COMPANIES["tallgrass"] if key == "c03" else company
        stored_title = {"c01": "Director of Marketing", "c03": "Art Director"}.get(key, title)
        row = {
            "contact_id": key,
            "full_name": fake.name(),
            "job_title": stored_title,
            "company": stored_company,
            "company_domain": dom(company),
            "tier": tier,
            "rank": rank,
            "country": "US",
            "is_buyer": key != "c11",
            "stored_signals": [],
        }
        if key == "c03":
            row["stored_signals"].append({
                "type": "job_change", "summary": f"Joined {stored_company} as Art Director",
                "event_date": ago(800), "detected_on": ago(90), "source": "linkedin_profile",
            })
        if key == "c08":
            row["stored_signals"].append({
                "type": "promotion", "summary": "Promoted to Sales Director (undated)",
                "event_date": None, "detected_on": ago(240), "source": "email_domain_guess",
            })
        out.append(row)
    return out


def profiles() -> dict:
    p = {}
    for key, title, co, _tier, _rank in PEOPLE:
        p[key] = [{"title": title, "company": COMPANIES[co], "start": ago(900), "end": None}]
    p["c01"] = [
        {"title": "VP Marketing", "company": COMPANIES["lumen"], "start": ago(40), "end": None},
        {"title": "Director of Marketing", "company": COMPANIES["lumen"],
         "start": ago(1100), "end": ago(41)},
    ]
    p["c03"] = [
        {"title": "Creative Director", "company": COMPANIES["harbor"], "start": ago(20),
         "end": None},
        {"title": "Art Director", "company": COMPANIES["tallgrass"], "start": ago(800),
         "end": ago(25)},
    ]
    p["c05"] = [
        {"title": "Head of Growth", "company": COMPANIES["bluefin"], "start": ago(700),
         "end": None},
        {"title": "Advisor", "company": COMPANIES["fernway"], "start": ago(30), "end": None},
    ]
    p["c08"] = [{"title": "Sales Director", "company": COMPANIES["quarry"], "start": ago(1500),
                 "end": None}]
    return p


def posts() -> dict:
    copper = COMPANIES["copper"]
    return {
        "c04": [
            {"text": f"We're hiring a Senior Brand Designer at {copper}. Come build a "
                     "calmer health brand with us.", "posted_on": ago(3),
             "url": "https://social.example.com/p/1001", "is_repost": False},
            {"text": fake.sentence(nb_words=14), "posted_on": ago(60),
             "url": "https://social.example.com/p/1002", "is_repost": False},
            {"text": "Great read on retention marketing.", "posted_on": ago(2),
             "url": "https://social.example.com/p/1003", "is_repost": True},
        ],
        "c07": [
            {"text": "Ten years of Orchard Lane Studio this month. Thank you to every client "
                     "who trusted us with their story.", "posted_on": ago(2),
             "url": "https://social.example.com/p/1004", "is_repost": False},
        ],
        "c09": [
            {"text": "Spring line pricing test results are in: bundles beat discounts.",
             "posted_on": ago(5), "url": "https://social.example.com/p/1005",
             "is_repost": False},
        ],
        "c11": [
            {"text": "Shot our first recipe series in the new test kitchen.",
             "posted_on": ago(9), "url": "https://social.example.com/p/1006",
             "is_repost": False},
        ],
    }


def news() -> dict:
    lumen, tall, fern = COMPANIES["lumen"], COMPANIES["tallgrass"], COMPANIES["fernway"]
    return {
        dom(lumen): [
            {"title": f"{lumen} launches the Arc trail stove", "published_on": ago(2),
             "outlet": "Gear Daily", "url": "https://news.example.com/a1"},
            {"title": f"First look: the Arc trail stove from {lumen} launches in May",
             "published_on": ago(1), "outlet": "Outdoor Wire", "url": "https://news.example.com/a2"},
            {"title": f"{lumen} reports Q4 revenue up 18%", "published_on": ago(3),
             "outlet": "Retail Ledger", "url": "https://news.example.com/a3"},
            {"title": f"{lumen} launches the Arc trail stove", "published_on": ago(2),
             "outlet": "Syndicated copy", "url": "https://news.example.com/a4"},
            {"title": f"{lumen} named best gear brand of 2024", "published_on": ago(400),
             "outlet": "Gear Daily", "url": "https://news.example.com/a5"},
        ],
        dom(tall): [
            {"title": f"{tall} opens a second distribution center in Denver",
             "published_on": ago(4), "outlet": "Supply Chain Today",
             "url": "https://news.example.com/b1"},
        ],
        dom(fern): [
            {"title": f"{fern} wins regional design award for its spring campaign",
             "published_on": ago(6), "outlet": "Design Notes", "url": "https://news.example.com/c1"},
            {"title": "Ten kitchen trends to watch", "published_on": ago(2),
             "outlet": "Home Weekly", "url": "https://news.example.com/c2"},
        ],
    }


def jobs() -> dict:
    return {
        dom(COMPANIES["lumen"]): [
            {"title": "Senior Software Engineer", "posted_on": ago(6), "country": "US",
             "location": "Remote", "url": "https://jobs.example.com/l1"},
            {"title": "Brand Designer", "posted_on": ago(10), "country": "US",
             "location": "Portland, OR", "url": "https://jobs.example.com/l2"},
            {"title": "Warehouse Associate", "posted_on": ago(12), "country": "PH",
             "location": "Manila", "url": "https://jobs.example.com/l3"},
            {"title": "Marketing Coordinator", "posted_on": ago(70), "country": "US",
             "location": "Portland, OR", "url": "https://jobs.example.com/l4"},
        ],
        dom(COMPANIES["copper"]): [
            {"title": "Senior Brand Designer", "posted_on": ago(4), "country": "US",
             "location": "Austin, TX", "url": "https://jobs.example.com/k1"},
        ],
        dom(COMPANIES["quarry"]): [
            {"title": "Data Engineer", "posted_on": ago(8), "country": "US",
             "location": "Chicago, IL", "url": "https://jobs.example.com/q1"},
        ],
    }


def site_snapshots() -> dict:
    lumen, tall, orchard = COMPANIES["lumen"], COMPANIES["tallgrass"], COMPANIES["orchard"]
    about = (f"{tall} makes durable outdoor gear for people who camp with kids. We test "
             "every product on real family trips and repair what we sell for life. Our "
             "packs, shelters and camp kitchens are designed in Colorado and built by "
             "partners we visit every season. We publish our repair rates, our material "
             "sources and our return numbers each spring, because a family should know "
             "what they are buying before a long weekend in the mountains. ")
    old_team = {fake.name(): role for role in
                ("Executive Producer", "Editor", "Colorist", "Producer", "Studio Manager")}
    new_team = dict(old_team)
    first = next(iter(old_team))
    new_team[first] = "Head of Production"
    new_team[fake.name()] = "Senior Animator"
    return {
        dom(lumen): [{
            "previous": {"url": f"https://{dom(lumen)}/work", "kind": "case_studies",
                         "items": {"w1": "Trail kitchen kit relaunch", "w2": "Winter catalog"}},
            "current": {"url": f"https://{dom(lumen)}/work", "kind": "case_studies",
                        "items": {"w1": "Trail kitchen kit relaunch", "w2": "Winter catalog",
                                  "w3": "Arc stove launch film"}},
        }],
        dom(tall): [{
            "previous": {"url": f"https://{dom(tall)}/about", "kind": "about",
                         "text": about + " Copyright 2025."},
            "current": {"url": f"https://{dom(tall)}/about", "kind": "about",
                        "text": about + " Copyright 2026."},
        }],
        dom(orchard): [
            {"previous": {"url": f"https://{dom(orchard)}/team", "kind": "team",
                          "people": old_team},
             "current": {"url": f"https://{dom(orchard)}/team", "kind": "team",
                         "people": new_team}},
            {"previous": {"url": f"https://{dom(orchard)}/services", "kind": "services",
                          "items": {f"s{i}": f"Old service {i}" for i in range(6)}},
             "current": {"url": f"https://{dom(orchard)}/services", "kind": "services",
                         "items": {f"n{i}": f"New service {i}" for i in range(6)}}},
        ],
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "contacts.json": contacts(),
        "profiles.json": profiles(),
        "posts.json": posts(),
        "news.json": news(),
        "jobs.json": jobs(),
        "site_snapshots.json": site_snapshots(),
        "meta.json": {"demo_today": DEMO_TODAY.isoformat(), "seed": 2731},
    }
    for name, payload in files.items():
        (OUT / name).write_text(json.dumps(payload, indent=2) + "\n")
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
