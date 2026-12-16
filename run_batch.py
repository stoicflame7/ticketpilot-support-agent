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
        print(f"  SOURCES: {result['sources']}")
        results.append({"id": ticket["id"], "subject": ticket["subject"], **result})

    with open("triage_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    done = [r for r in results if "error" not in r]
    used_search = [r["id"] for r in done if "search_policy_docs" in r["tools_called"]]
    cited = [r["id"] for r in done if r["sources"]]
    print("\n--- SUMMARY ---")
    print(f"Tickets triaged: {len(done)} of {len(tickets)}")
    print(f"Tickets that searched the policy docs: {len(used_search)} {used_search}")
    print(f"Tickets whose reply cites a policy chunk: {len(cited)} {cited}")
    print(f"Tickets that hit the safety cap: {sum(1 for r in done if r['hit_cap'])}")


if __name__ == "__main__":
    main()