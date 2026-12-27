"""Extract product fractions and recoveries from saved runs without solving columns."""
import ast
import csv
from pathlib import Path


def rows(source):
    case = ["PR", "0", "", "", ""]
    columns = []
    for line in Path(source).read_text().splitlines():
        if line.startswith("case "):
            case = line.split()[1:]
        elif line.startswith(("0 (", "1 (")):
            columns.append(ast.literal_eval(line[line.index("["):]))
        elif line.startswith("total "):
            first, second = columns
            indirect = case[1] == "1"
            products = [*second, first[1]] if indirect else [first[0], *second]
            feed = [100/3]*3 if source == "emtir.log" else [33, 33, 34]
            values = []
            for (_, flow, fractions), component, amount in zip(products, "abc", feed):
                purity = fractions[component]
                values.extend([purity, flow * purity / amount])
            yield [case[0], "indirect" if indirect else "direct", *case[2:], line.split()[1], *values]
            columns = []
            case[1] = "1"


with open("products.csv", "w", newline="") as out:
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["model", "sequence", "efficiency", "position1", "position2", "reboiler_kW",
                     "purity_a", "recovery_a", "purity_b", "recovery_b", "purity_c", "recovery_c"])
    for log, count in [("patil.log", 2), ("emtir.log", 72)]:
        records = list(rows(log))
        assert len(records) == count
        writer.writerows(records)
