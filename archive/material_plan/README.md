# Material Plan · Odoo 19 add-on prototype

An internal user can enter two CSV blocks in a temporary scenario. The wizard calculates shortages and a completion horizon without posting live purchases. It does not read Odoo inventory. The pure Python engine and file checks ran locally. The ORM interface and the database integration test have not been run in an Odoo instance.

## Try without Odoo

```sh
python check_engine.py -v
python -c "from engine import plan,format_rows,SAMPLE,LINKS; print(format_rows(plan(SAMPLE,LINKS)))"
```

Ten kits require ten frames and twenty panels. Stock covers two frames and three panels. The remaining eight frames consume 32 bolts, and seventeen panels consume 34. Subtract the twelve available bolts once. The shortage of 54 rounds up to 60 in packs of ten. Shared demand must be combined before subtracting stock or rounding.

The forward topological pass consumes inventory and propagates only new production. The reverse pass computes the longest active lead-time path assuming unlimited parallel capacity and a common delivery date. The sample takes eight days. Cycles, unknown items and duplicate edges reject the whole calculation. The graph traversal takes O(V + E) time and space.

## Integration test in an isolated development database

Place the material_plan directory in a custom add-ons path alongside your standard Odoo 19 paths. Configure PostgreSQL and an empty disposable database in your Odoo development environment. Use the configured Odoo command, for example:

```sh
odoo-bin -d material_plan_test -i material_plan --test-enable --test-tags /material_plan --stop-after-init
```

Start Odoo normally on that database. Open Material Plan as an internal user and calculate the sample. Check that editing a CSV clears stale output and that adding Bolt,Kit,1 reports a cycle. Transient records expire and are unsuitable for permanent order history.
