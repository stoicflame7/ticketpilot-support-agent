import json

from agent import triage_ticket


def main() -> None:
    with open("eval_tickets.json", encoding="utf-8") as f:
        tickets = json.load(f)

    rows = []
    for ticket in tickets:
        print(f"\n{ticket['id']}: {ticket['subject']}")
        expected_policy = ticket["expected_policy"]
        try:
            result = triage_ticket(ticket)
        except Exception as e:  # a failed call counts as a failed check
            print(f"  FAIL  error: {str(e)[:120]}")
            rows.append({"id": ticket["id"], "passed": False, "error": str(e)[:300]})
            continue

        category_ok = result["category"] == ticket["expected_category"]
        policy_ok = expected_policy is None or any(s.startswith(expected_policy) for s in result["sources"])
        passed = category_ok and policy_ok
        print(
            f"  {'PASS' if passed else 'FAIL'}  category={result['category']} (expected {ticket['expected_category']})"
            f"  sources={result['sources']} (expected {expected_policy})"
        )
        rows.append(
            {
                "id": ticket["id"],
                "subject": ticket["subject"],
                "expected_category": ticket["expected_category"],
                "expected_policy": expected_policy,
                "category": result["category"],
                "sources": result["sources"],
                "tools_called": result["tools_called"],
                "reply": result["reply"],
                "category_ok": category_ok,
                "policy_ok": policy_ok,
                "passed": passed,
            }
        )

    scored = [r for r in rows if "error" not in r]
    with_policy = [r for r in scored if r["expected_policy"]]
    passes = sum(1 for r in rows if r["passed"])
    print("\n--- EVAL SUMMARY ---")
    print(f"Checks run: {len(rows)}")
    print(f"Overall accuracy: {passes}/{len(rows)} = {100 * passes / len(rows):.0f}%")
    print(f"Category accuracy: {sum(r['category_ok'] for r in scored)}/{len(scored)}")
    print(f"Policy citation accuracy: {sum(r['policy_ok'] for r in with_policy)}/{len(with_policy)}")
    print(f"Failing: {[r['id'] for r in rows if not r['passed']]}")

    with open("eval_results.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()