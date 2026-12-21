# Dispatch Lab

Choose a sample or edit quantities and rates. Clearing a rate disables that lane. The objective first maximizes units delivered, then minimizes total freight. The greedy comparison is suppressed in favour of a volume comparison if quantities differ. The input never leaves the browser.

## Run locally

From this folder, run `node test.mjs` and then `python -m http.server 8000 --bind 127.0.0.1`. Visit http://127.0.0.1:8000.

## Check a case by hand

Two warehouses each have ten units. Two stores each need ten. Rates are [[1,2],[2,20]]. Cheapest-first takes the rate of 1, forcing the other shipment onto the rate of 20. It costs 210. The two cross routes cost 40. A residual edge lets the solver cancel the original choice and reassign those units.

The solver augments the cheapest residual path until no more demand is reachable. Bellman-Ford handles the negative reverse costs. With F integer units shipped, a conservative bound is O(FVE) time and O(V+E) space. The browser uses three warehouses and three destinations. The library accepts up to 20 of each. This is linear freight pricing, with no truck activation fees, time windows, or service priorities.

The independent oracle enumerates feasible flows, including unfilled demand. Tests cover all 6,561 combinations of a small 2×2 domain and 500 deterministic 3×3 networks plus hand-checked and invalid inputs. This finite check does not prove correctness for every possible input.
