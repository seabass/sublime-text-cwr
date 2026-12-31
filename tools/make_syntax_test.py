"""Build syntax_test_cwr.V22 from the record layouts and a sample CWR file.

usage: python tools/make_syntax_test.py records.json sample.V22 syntax_test_cwr.V22

Every field of the first line of each record type in the sample is asserted. Synthetic
lines follow for the cases a sample rarely has: both ORN layouts, the chunked
640-character NAT title, a truncated line, an unknown record type and a line that does not
start with a record type. The sample must not contain real registration data: the test
file is published with the package.
"""
import sys

from layouts import Field, Layouts

KIND = {"HDR": "control", "GRH": "control", "GRT": "control", "TRL": "control", "NWR": "transaction",
        "REV": "transaction", "ISW": "transaction", "EXC": "transaction", "AGR": "transaction", "ACK": "transaction", "SOC": "transaction"}


def synthetic(record: str, fields: list[Field]) -> str:
    """A full-width line with a different character in each field."""
    line = record
    for index, field in enumerate(fields[1:]):
        numeric = "number" in field.slug or "date" in field.slug
        line += ("0123456789"[index % 10] if numeric else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[index % 26]) * field.size
    return line


def assertions(line: str, fields: list[Field]) -> list[str]:
    """The line, then one assertion per field that the line is long enough to hold."""
    out = [line, "# <- meta.record.%s.cwr meta.field.record-type.cwr" % KIND.get(line[:3], "detail")]
    for field in fields[1:]:
        if field.start > len(line):
            break
        carets = "^" * min(field.size, len(line) - field.start + 1)
        out.append("#" + " " * (field.start - 2) + carets + " meta.field.%s.cwr" % field.slug)
    return out


def build(layouts: Layouts, sample: list[str]) -> list[str]:
    out = ['# SYNTAX TEST "Packages/CWR/CWR.sublime-syntax"']
    seen = set()
    for line in sample:
        record = line[:3]
        if record not in seen and layouts.has(record, "CWR22"):
            seen.add(record)
            out += assertions(line, layouts.latest(record))

    orn22, orn21 = layouts.fields("ORN", "CWR22"), layouts.fields("ORN", "CWR21")
    line = synthetic("ORN", orn22)
    out += assertions(line[:162] + " " * 25 + line[187:], orn22)
    out += assertions(synthetic("ORN", orn21), orn21)
    out += assertions(synthetic("NAT", layouts.latest("NAT")), layouts.latest("NAT"))
    out += assertions(synthetic("SOC", layouts.latest("SOC")), layouts.latest("SOC"))

    nwr = next(line for line in sample if line.startswith("NWR"))
    out += assertions(nwr[:40], layouts.latest("NWR"))
    out += [
        nwr[:19] + "TITLE IS A SYMBOL",
        "#                  ^^^^^^^^^^^^^^^^^ entity.name.section.cwr",
        "#  ^^^^^^^^^^^^^^^^ comment.line.sequence.cwr",
        "XYZ0000000000000001UNKNOWN RECORD TYPE",
        "# <- - meta.record - meta.field",
        "#  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ - meta.record - meta.field",
        " " + nwr[:60],
        "# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ - meta.record - meta.field",
        next(line for line in sample if line.startswith("TRL")),
        "# <- meta.record.control.cwr keyword.control.record.cwr",
    ]
    return out


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    with open(sys.argv[2], encoding="latin-1") as handle:
        sample_lines = handle.read().splitlines()
    test = build(Layouts(sys.argv[1]), sample_lines)
    with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(test) + "\n")
    print("%d lines, %d assertions" % (len(test), sum(line.startswith("#") for line in test) - 1))
