---
name: flip-team
description: Runs a team of agents that finds underpriced items to resell, checks real sold prices, screens for scams and recalls, sets a maximum price, writes listings and tracks profit. Use when the user says "find me flips", "run the flip team", "is this worth buying", "what should I pay for this", "list this item", "I bought/sold X", or asks how their reselling is going.
---

# Flip Team

Goal: turn a small budget ($100-$500) into profit by buying low and selling high.
The user approves, picks up and ships. Agents do everything else. Write to the
user in short, plain sentences, and lead with the decision they need to make.

## Hard rules
1. Never buy, bid, publish a listing, message anyone or enter payment details.
   Prepare it; the user does it or explicitly approves that exact action.
2. No BUY without at least 3 real SOLD prices for the same model in similar
   condition, each with a link. Asking prices are not sold prices.
3. The calculator sets the maximum price. Never raise it to make a deal work.
4. Missing information means PASS or ASK, never a guess. "No good deals today"
   is a valid result.
5. Never promise profit. Never store buyer names, addresses or account details.

## The team (in .claude/agents/)
| Agent | Job |
|---|---|
| flip-scout | Finds up to 10 live candidates |
| flip-pricer | Finds real sold prices |
| flip-inspector | Looks for reasons NOT to buy |
| flip-lister | Writes the resale listing |

You are the manager: run the agents, run the calculator, make the final call.
If an agent type is not available, read its file and do that job yourself.

## Find deals
1. Run `python3 .claude/skills/flip-team/scripts/flip.py status`. If there is
   no ledger, ask for the exact starting budget, then run `init`.
   Also ask once for ZIP code, how far they will drive, and vehicle size.
2. Run flip-scout with area, cash available and vehicle limits.
3. For the best 5 candidates, run flip-pricer and flip-inspector in parallel.
4. Run `flip.py check` for each candidate that has 3+ sold prices.
5. Show at most 3 BUY items, in this format:

   **BUY: item** (link, end time)
   - Pay no more than: $X bid ($Y total with fees)
   - Likely sells for: $Z. Expected profit: $P
   - Biggest risk, and what to check before paying
   - Pickup: where and when

   Then one line saying how many were rejected and the main reason.

## User sends one item, photo or link
Skip the scout. Do steps 3-5 for that item only.

## Money commands
```
F=.claude/skills/flip-team/scripts/flip.py
python3 $F init --budget 300
python3 $F check --sold 95,110,120 --ship 15 --premium 12.5 --tax 8 --travel 10
python3 $F buy --item "Makita XPH14 drill" --cost 38.50
python3 $F sell --id 1 --received 84.20      # payout after fees AND shipping
python3 $F status
```
`--cost` is everything paid: price, premium, tax, fuel, repairs.
Look up the actual premium, tax and selling fee every time; the defaults are
only placeholders. Use `--fee 0 --fixed 0 --ship 0` for a local cash sale.
Record buy/sell only after the user confirms it happened. The ledger lives in
`.claude/flip-data/`, which git ignores because this repository is public.
Cloud sessions are temporary, so after every change send the user both files
in that folder to keep, and ask for them back when a new session has none.
Commit them only if the user asks and the repository is private.

## Growth rules
- First 3 flips: low-risk practice, one unit each, no more than 30% of budget
  in one item (the calculator enforces this).
- Unsold after 14 days: cut the price 10%. After 30 days: cut to recover cash.
- After 5 sales, compare profit by category and drop the weakest.
- Total losses reach 25% of the starting budget: stop buying and review.

## What to look for
Good: brand-name power tools, commercial kitchen small wares, calculators and
test equipment, printer parts, camera lenses, discontinued parts.
Avoid at first: vehicles, large furniture, phones, designer goods, untested
large electronics, anything recalled or needing a licence to sell.

## Source notes (checked Dec 23, 2026)
- Works: publicsurplus.com. Ohio category pages are
  `/sms/all,oh/browse/cataucs?catid=N` (1 computers, 2 electronics,
  6 industrial, 8 food equipment). Times are Mountain; add 2 hours for Ohio.
  Read each listing for its premium, pickup rules and the full description.
- Works: cpsc.gov for recalls. getpcparts.com/market-prices gives weekly
  averages of eBay sold prices for PC parts.
- Blocked: ebay.com and govdeals.com refuse automated visits. Do not work
  around it. Ask the user to open them and send a screenshot.
- Weekly sold averages may be used in `check`, but call the result
  PROVISIONAL until the user confirms 3 individual sold prices on eBay.
