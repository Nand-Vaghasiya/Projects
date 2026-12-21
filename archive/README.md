# Business applications · Nand Vaghasiya

Three independently runnable projects about operational decisions. All examples use synthetic data.

| Question | Project | Quick check |
| --- | --- | --- |
| Which lanes minimize freight while maximizing service? | [Dispatch Lab](dispatch) | 7,061 small transport networks compared with exhaustive search |
| Can 32 customers reserve the same 10 items? | [Stockbook](stockbook) | 8 tests for concurrent requests, retries, state transitions and reconciliation |
| How many parts do we need when assemblies share components? | [Material Plan](material_plan) | 9 engine and file checks including a 2,000-node chain |

The folders contain setup steps, sample cases and limitations. The Odoo interface and its TransactionCase still require an Odoo 19 test database. The planning engine itself runs with standard Python.

## Reproduce

Run the following from this folder with Python 3.12 and Node.js 22 or later. Use a virtual environment. All data stays local.

```sh
python -m pip install -r stockbook/requirements.txt
python -m unittest discover -s stockbook -v
python material_plan/check_engine.py -v
node dispatch/test.mjs
```

Run the Dispatch Lab interface locally using the instructions in its folder.
