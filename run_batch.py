import json

from agent import triage_ticket


def main() -> None:
    with open("tickets.json", encoding="utf-8") as f:
        tickets = json.load(f)

    results = []
    for ticket in tickets:
        print(f"\n{ticket['id']}: {ticket['subject']}")
        try:
            result = triage_ticket(ticket)
        except Exception as e:  # keep going if one ticket fails, e.g. a busy API
            print(f"  FAILED: {str(e)[:150]}")
            results.append({"id": ticket["id"], "subject": ticket["subject"], "error": str(e)[:300]})
            continue

        print(f"  CATEGORY: {result['category']}")
        print(f"  TOOLS: {result['tools_called']}")
        print(f"  REPLY: {result['reply']}")
        results.append({"id": ticket["id"], "subject": ticket["subject"], **result})

    with open("triage_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    done = [r for r in results if "error" not in r]
    two_tools = [r["id"] for r in done if len(set(r["tools_called"])) >= 2]
    print("\n--- SUMMARY ---")
    print(f"Tickets triaged: {len(done)} of {len(tickets)}")
    print(f"Tickets that used 2+ different tools: {len(two_tools)} {two_tools}")
    print(f"Tickets that hit the safety cap: {sum(1 for r in done if r['hit_cap'])}")
    categories: dict[str, int] = {}
    for r in done:
        categories[str(r["category"])] = categories.get(str(r["category"]), 0) + 1
    print(f"Categories: {categories}")


if __name__ == "__main__":
    main()