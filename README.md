# Nand Vaghasiya · Software projects

Three interactive applications with local setup guides, sample data and automated tests. Each folder includes a screenshot and a reproducible example.

| Project | Try this | Implementation | Tests |
| --- | --- | --- | ---: |
| [Benchline](benchline) | Assign a repair to a qualified technician, then try to double-book the slot. | Odoo 19, Python, Owl, PostgreSQL | 16 |
| [ForgeERP](forgeerp) | Assemble 12 lamps for a 14-unit order and reconcile the stock value with the journal. | FastAPI, PostgreSQL, JavaScript | 9 |
| [QueryScope](queryscope) | Compare a customer lookup across 60,000 orders with and without an index. | PGlite, Web Workers, CodeMirror | 11 |

**Quick start** — With Node.js 22.12+ installed, open the SQL workbench from a terminal.

```sh
git clone https://github.com/Nand-Vaghasiya/Projects.git
cd Projects/queryscope
npm ci
npm test
npm run dev
```

The other two applications use PostgreSQL. Follow the instructions in each project directory to create separate local databases.

## Benchline

[![Repair assignment and deadlines in Odoo](benchline/desk.webp)](benchline)

## ForgeERP

[![Material availability and purchase requirements](forgeerp/screen.webp)](forgeerp)

## QueryScope

[![Comparing two PostgreSQL execution plans](queryscope/screen.webp)](queryscope)

[Earlier experiments](archive) cover stock reservations, multi-level material planning and minimum-cost freight allocation.
