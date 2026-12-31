"""Record layouts shared by the build scripts.

A layout is the ordered list of fields of one CWR record type, read from the JSON file
that extract.py writes.
"""
import json
import re
from typing import NamedTuple

VERSIONS = ("CWR21", "CWR22")


class Field(NamedTuple):
    key: str      # property name in cwrphp, e.g. "PRCollectionShare"
    name: str     # name in the CWR specification, e.g. "PR Collection Share"
    start: int    # first column, counted from 1
    size: int
    format: str   # A alphanumeric, N numeric, D date, T time, L lookup, B boolean, F flag

    @property
    def slug(self) -> str:
        """The field name as it appears in the meta.field.<slug>.cwr scope."""
        name = self.name.replace("#", " number ")
        name = name.replace("Indicatora", "Indicator")  # typo in the cwrphp field names
        return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


class Layouts:
    def __init__(self, path: str) -> None:
        with open(path, encoding="utf-8") as handle:
            self._data = json.load(handle)

    def has(self, record: str, version: str) -> bool:
        return record in self._data[version]

    def owner(self, record: str, version: str) -> str:
        """The class that defines the fields: SPU and OPU both resolve to SPU_or_OPU."""
        entry = self._data[version][record]
        return record if entry["fields"] else self.owner(entry["extends"], version)

    def renames(self, record: str, version: str) -> dict[str, str]:
        """Fields that this record names differently from the layout it reuses, by key."""
        return self._data[version][record].get("renames", {})

    def fields(self, record: str, version: str) -> list[Field]:
        entry = self._data[version][self.owner(record, version)]
        names = self.renames(record, version)
        return [Field(f[0], names.get(f[0], f[1]), int(f[2]), int(f[3]), f[4]) for f in entry["fields"]]

    def latest_version(self, record: str) -> str:
        """CWR 2.2, or 2.1 for a record that 2.2 does not define."""
        return "CWR22" if self.has(record, "CWR22") else "CWR21"

    def latest(self, record: str) -> list[Field]:
        return self.fields(record, self.latest_version(record))

    def record_types(self) -> list[str]:
        """Every concrete record type of either version, e.g. "NWR"."""
        names = set()
        for version in VERSIONS:
            names.update(n for n, entry in self._data[version].items() if not entry["abstract"])
        return sorted(names)
