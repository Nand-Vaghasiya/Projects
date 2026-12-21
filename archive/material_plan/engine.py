"""Whole-unit materials planning. The engine has no Odoo dependency."""
import csv
import io
import re
from graphlib import CycleError, TopologicalSorter

SAMPLE = """item,on_hand,demand,pack,lead_days
Kit,0,10,1,1
Frame,2,0,1,2
Panel,3,0,1,3
Bolt,12,0,10,4
Paint,2,0,5,2"""
LINKS = """parent,component,quantity
Kit,Frame,1
Kit,Panel,2
Frame,Bolt,4
Panel,Bolt,2
Frame,Paint,1"""


def rows(text, header):
    if not isinstance(text, str) or len(text) > 200000:
        raise ValueError('Missing or oversized CSV')
    try:
        table = csv.reader(io.StringIO(text.strip()), strict=True, skipinitialspace=True)
        if next(table, []) != header.split(','):
            raise ValueError('Expected header ' + header)
        for i, row in enumerate(table, 2):
            if len(row) != len(header.split(',')):
                raise ValueError(f'Wrong column count at line {i}')
            yield [cell.strip() for cell in row]
    except csv.Error as exc:
        raise ValueError('Invalid CSV quoting') from exc


def number(text, minimum=0):
    if not re.fullmatch('[0-9]{1,7}', text) or int(text) < minimum:
        raise ValueError('Invalid whole quantity or lead time')
    return int(text)


def plan(items, links):
    """Accumulate every parent's demand before consuming a shared component."""
    catalog, demand, children, parents = {}, {}, {}, {}
    for code, available, orders, pack, lead in rows(items, 'item,on_hand,demand,pack,lead_days'):
        if code in catalog or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,39}', code):
            raise ValueError('Invalid or duplicate item: ' + code)
        catalog[code] = number(available), number(pack, 1), number(lead)
        demand[code] = number(orders)
        children[code], parents[code] = {}, set()
    if not catalog:
        raise ValueError('No items supplied')
    for parent, child, amount in rows(links, 'parent,component,quantity'):
        if parent not in catalog or child not in catalog:
            raise ValueError('Unknown item in component list')
        if parent in parents[child]:
            raise ValueError('Duplicate component line')
        parents[child].add(parent)
        children[parent][child] = number(amount, 1)
    try:
        order = list(TopologicalSorter(parents).static_order())
    except CycleError as exc:
        raise ValueError('Component cycle: ' + ' / '.join(exc.args[1])) from exc

    output = {}
    for item in order:
        stock, pack, lead = catalog[item]
        net = max(0, demand[item] - stock)
        units = ((net + pack - 1) // pack) * pack
        output[item] = dict(item=item, required=demand[item], used=min(stock, demand[item]),
                            make=units if children[item] else 0, buy=0 if children[item] else units,
                            excess=units-net, days=0)
        for child, count in children[item].items():
            demand[child] += units * count
            if demand[child] > 10**12:
                raise ValueError('Exploded demand exceeds planning limit')
    for item in reversed(order):
        row = output[item]
        if row['make'] or row['buy']:
            row['days'] = catalog[item][2] + max(
                (output[c]['days'] for c in children[item]), default=0)
    return [output[k] for k in catalog]


def format_rows(result):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(result[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(result)
    return stream.getvalue()
