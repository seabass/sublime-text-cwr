"""Read the CWR 2.1 and 2.2 record layouts out of a cwrphp checkout.

usage: python tools/extract.py path/to/cwrphp records.json

cwrphp (https://github.com/seabass/cwrphp) declares every field of every record with an
_addField() call that gives its name, start column, size and format. This script collects
those calls into one JSON file, which the other scripts read through layouts.py.
"""
import glob
import json
import os
import re
import sys

FORMATS = {"ALPHANUMERIC": "A", "BOOLEAN": "B", "FLAG": "F", "DATE": "D", "NUMERIC": "N", "TIME": "T", "LOOKUP": "L"}

# The 19-character prefix of every transaction header and detail record (PrefixHeader trait).
PREFIX = [
    ["RecordType", "Record Type", 1, 3, "A"],
    ["TransactionSequenceNumber", "Transaction Sequence #", 4, 8, "N"],
    ["RecordSequenceNumber", "Record Sequence #", 12, 8, "N"],
]

# A record that reuses another record's layout under its own field names, as SOC does with ACK.
RENAME_CALL = re.compile(r"->field\('(\w+)'\)->setName\('([^']+)'\)")
FIELD_CALL = re.compile(r"(addPrefixData\(\))|_addField\('(\w+)',\s*\[(.*?)\n\t\t\]\)", re.S)


def setting(body: str, key: str) -> str:
    """The value of one "Key" => value line inside an _addField() array."""
    match = re.search(r'"%s"\s*=>\s*(.+?),?\s*$' % key, body, re.M)
    if not match:
        raise ValueError("no %s in field definition: %s" % (key, body[:80]))
    return match.group(1).strip('",')


def read_record(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    # Field definitions that cwrphp has commented out must not be picked up. No string in
    # these files contains "/*", so a plain pattern is enough.
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    fields = []
    for call in FIELD_CALL.finditer(source):
        if call.group(1):
            fields += PREFIX
            continue
        body = call.group(3)
        fmt = re.search(r"FORMAT_TYPE_(\w+)", body).group(1)
        fields.append([call.group(2), setting(body, "Name"), int(setting(body, "Start")), int(setting(body, "Size")), FORMATS[fmt]])
    parent = re.search(r"class \w+ extends ([\\\w]+)", source).group(1).split("\\")[-1]
    renames = dict(RENAME_CALL.findall(source))
    return {"fields": fields, "extends": parent, "abstract": "abstract class" in source, "renames": renames}


def main(cwrphp: str, target: str) -> None:
    records = {}
    for version in ("CWR21", "CWR22"):
        records[version] = {}
        for path in sorted(glob.glob("%s/src/Cwrphp/Model/%s/Record/*/*.php" % (cwrphp, version))):
            name = os.path.basename(path)[:-4]
            if not name.startswith("Base"):
                records[version][name] = read_record(path)
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(records, handle, indent=1)
    print("%d CWR 2.1 and %d CWR 2.2 record classes written to %s" % (len(records["CWR21"]), len(records["CWR22"]), target))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
