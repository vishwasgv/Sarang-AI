"""Training and held-out data for the learned router. Labels: docs | data | both | none.

Training questions are generated from templates (synthetic). The held-out set is hand-written and uses different
phrasing, plus the 22 evaluation-case questions; none of it is used for training or early stopping.
"""
import json
import random
from pathlib import Path

LABELS = ["docs", "data", "both", "none"]
CASES = Path(__file__).resolve().parents[3] / "evaluation" / "datasets" / "cases.json"

SKUS = ["WID-100", "BOL-200", "CAB-300", "PAD-400", "ABC-12", "XYZ-900", "LMN-55", "GHT-7", "QRS-310", "TUV-88"]
NAMES = ["widget", "bolt", "cable", "pad", "bracket", "gasket", "filter", "valve", "hinge", "washer"]
DOCS = ["inventory policy", "returns policy", "supplier terms", "sales guidelines", "company handbook"]
TOPICS = ["minimum stock level", "return window", "supplier delivery time", "payment terms", "discount limits", "refund process",
          "damaged goods handling", "reorder rule", "warranty terms", "late delivery penalties", "approval thresholds",
          "price change notice", "restocking fee", "shipping responsibility", "credit note rules"]
RULES = ["minimum level", "reorder point", "target stock level", "approval limit", "return window", "discount cap"]

GREETINGS = ["hi", "hello", "hey there", "good morning", "good afternoon", "thanks", "thank you very much", "what can you do",
             "who are you", "what can you help me with", "hello, how are you", "hey, thanks!", "good evening team"]

DOC_T = ["What is the {t}?", "Explain our {t}.", "What does the {d} say about the {t}?", "How does the {t} work here?",
         "Can you summarize the {t}?", "What are the rules for {t}?", "Tell me about {t}.", "Is there a policy on {t}?"]
DATA_T = ["How many units of {s} do we have?", "What is the stock of {s}?", "Show sales for {s}.", "Total purchases of {s}?",
          "Value of inventory for {s}", "Is there a mismatch for {s}?", "What is the unit cost of the {n}?", "How much {n} have we sold?",
          "Current quantity of {n}", "Reconcile {s}", "Revenue from {s} this year", "Purchase history for {s}", "Stock count for {s}"]
BOTH_T = ["According to the {d}, is {s} below the {r} and how many should we order?", "Does {s} meet the {r} in our {d}?",
          "Based on the {d}, what should we do about {s} stock?", "How many {n}s to reorder per the {d}?",
          "Compare {s} stock with the {r}.", "Is {n} stock compliant with the {d}?", "Check {s} against the {r} from the {d}.",
          "Following the {d}, do we need to restock {s}?"]


def synthetic(n_per_class: int = 100, seed: int = 7) -> list[tuple[str, str]]:
    """Enumerate every template/slot combination, then sample without replacement (never loops)."""
    import itertools
    rng, out = random.Random(seed), []
    slots = dict(t=TOPICS, d=DOCS, s=SKUS, n=NAMES, r=RULES)
    for label, templates in (("docs", DOC_T), ("data", DATA_T), ("both", BOTH_T)):
        pool = set()
        for tpl in templates:
            names = [n for n in slots if "{" + n + "}" in tpl]
            for combo in itertools.product(*(slots[n] for n in names)):
                pool.add(tpl.format(**dict(zip(names, combo))))
        pool = sorted(pool)
        out += [(q, label) for q in rng.sample(pool, min(n_per_class, len(pool)))]
    for g in GREETINGS:
        out += [(g, "none"), (g.capitalize() + "!", "none"), (g + " :)", "none")]
    return sorted(set(out))


HELD_OUT_PARAPHRASES = [
    ("What happens if a customer wants to send back an item after a month?", "docs"),
    ("Who pays shipping when we return goods to a supplier?", "docs"),
    ("Are there restrictions on discounts we can give to buyers?", "docs"),
    ("How long do suppliers have to deliver after we place an order?", "docs"),
    ("What does our handbook say about damaged goods on arrival?", "docs"),
    ("Explain the rule for when we must buy more inventory.", "docs"),
    ("Is there a cap on how much discount a salesperson can offer?", "docs"),
    ("What are the payment terms we agreed with vendors?", "docs"),
    ("Tell me about the refund timeline.", "docs"),
    ("Which kinds of products can't be returned?", "docs"),
    ("What did we sell of WID-100 last quarter?", "data"),
    ("Give me the stock count for the cable product CAB-300.", "data"),
    ("Does PAD-400 add up between purchases, sales and what is on the shelf?", "data"),
    ("How much money is tied up in BOL-200 inventory?", "data"),
    ("List the purchases we made for WID-100.", "data"),
    ("How many CAB-300 units are on hand right now?", "data"),
    ("Total revenue from BOL-200?", "data"),
    ("Show recorded versus expected quantity for PAD-400.", "data"),
    ("What is the quantity and unit cost of the widget?", "data"),
    ("Any shortfall on the bolts?", "data"),
    ("Per our reorder rules, should we restock CAB-300 and by how much?", "both"),
    ("Is WID-100 under the threshold defined in the policy, and what do we have on hand?", "both"),
    ("Given the returns policy, can we accept back the PAD-400 units sold in February?", "both"),
    ("Check CAB-300 stock against the minimum in our guidelines.", "both"),
    ("How many widgets should be ordered to hit the target level the policy mentions?", "both"),
    ("According to supplier terms, is the lead time a problem given WID-100 stock?", "both"),
    ("Using the discount rules, what would BOL-200 sales have been at the maximum discount?", "both"),
    ("Do we need to reorder PAD-400 under the inventory policy?", "both"),
    ("Hi there", "none"), ("What can you help me with?", "none"), ("Thanks a lot!", "none"),
    ("Good evening", "none"), ("Who are you?", "none"), ("hello, how does this work", "none"),
]

_CASE_ROUTE = {"document": "docs", "insufficient": "docs", "data": "data", "combined": "both", "no_tool": "none"}


def eval_case_questions() -> list[tuple[str, str]]:
    return [(c["question"], _CASE_ROUTE[c["category"]]) for c in json.loads(CASES.read_text(encoding="utf-8"))]


def held_out() -> list[tuple[str, str]]:
    return HELD_OUT_PARAPHRASES + eval_case_questions()
