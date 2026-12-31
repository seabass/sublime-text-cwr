"""Build CWR.sublime-syntax from the record layouts.

usage: python tools/build_syntax.py records.json CWR.sublime-syntax

A CWR record is one fixed-width line. The syntax matches the record type at the start of
the line and then walks a chain of contexts, one per field: each context matches as many
characters as the field is wide, scopes them, and hands over to the next field. A line that
ends early simply leaves the chain.
"""
import sys

from layouts import Field, Layouts

CONTROL = {"HDR", "GRH", "GRT", "TRL"}
TRANSACTION = {"AGR", "NWR", "REV", "ISW", "EXC", "ACK", "SOC"}
RECORD_TYPE_SCOPE = {
    "control": "keyword.control.record.cwr",
    "transaction": "entity.name.tag.record.cwr",
    "detail": "support.function.record.cwr",
}

# (field key, record type) pairs that are listed in Goto Symbol. SOC is left out: the NWR
# that always follows it carries the same title, and the work would be listed twice.
SYMBOLS = {("WorkTitle", "NWR"), ("SubmitterAgreementNumber", "AGR"), ("CreationTitle", "ACK")}
SEQUENCE_NUMBERS = {"TransactionSequenceNumber", "RecordSequenceNumber"}
BLANK = {"Filler", "Constant"}

# A scope per field format, and a second one for when the field before it has the same color.
SCOPE = {
    "A": ("string.unquoted", "variable.parameter"),
    "N": ("constant.numeric", "support.constant.numeric"),
    "D": ("constant.numeric.date", "support.constant.date"),
    "T": ("constant.numeric.time", "support.constant.time"),
    "L": ("storage.type.lookup", "variable.language.lookup"),
    "B": ("constant.language.boolean", "keyword.operator.word.boolean"),
    "F": ("constant.language.flag", "keyword.operator.word.flag"),
}

# Sublime Text's regex compiler overflows its stack on large counted repetitions
# ('.{1,640}' crashes the editor), so wide fields are matched in chunks of this size.
CHUNK = 80

# In ORN, CWR 2.1 keeps the V-ISAN and ISAN in columns 163-187. CWR 2.2 blanks that range
# and moves them to the end of the record.
ORN_V21_FIRST, ORN_V21_END = 163, 188

HEADER = """%YAML 1.2
---
# Sublime Text syntax for CISAC Common Works Registration files, CWR 2.1 and 2.2.
# Generated from the cwrphp record definitions at https://github.com/seabass/cwrphp.
# Every field carries a meta.field.<name>.cwr scope: put the caret on a value and press
# Ctrl+Alt+Shift+P (Ctrl+Shift+P on macOS) to see which field it is.
name: CWR (Common Works Registration)
scope: text.cwr
version: 2
file_extensions:
  - V21
  - V22
  - v21
  - v22
# A CWR header: HDR, the sender type (or the two leading digits of an 11-digit sender IPNN),
# the sender ID and name, then the EDI standard version (01.10; some senders write 02.10).
# Other CISAC EDI formats, such as IPI, also start with HDR but carry 01.00 there.
first_line_match: '^HDR(?:PB|SO|AA|WR|[0-9]{2})[0-9 ]{9}.{45}0[12]\\.[12]0'

contexts:
  main:"""


def family(scope: str) -> str:
    """The part of a scope that color schemes key their colors on."""
    return scope.split(".")[0]


class FieldScopes:
    """Chooses the scope of each field in turn, so that neighbors do not share a color."""

    def __init__(self, records: list[str], previous: str) -> None:
        self.records = records
        self.previous = previous

    def next(self, field: Field) -> str:
        meta = "meta.field.%s.cwr" % field.slug
        if field.key in BLANK:
            self.previous = None
            return meta
        if field.key in SEQUENCE_NUMBERS:
            self.previous = "comment"
            return meta + " comment.line.sequence.cwr"
        if any((field.key, record) in SYMBOLS for record in self.records):
            self.previous = "entity"
            return meta + " entity.name.section.cwr"
        scope, alternate = SCOPE[field.format]
        if family(scope) == self.previous and family(alternate) != self.previous:
            scope = alternate
        self.previous = family(scope)
        return "%s %s.cwr" % (meta, scope)


def field_contexts(name: str, field: Field, scope: str, following: str) -> list[str]:
    """The context (or, for a wide field, the chunked contexts) that match one field."""
    blocks = []
    remaining, part = field.size, 1
    while remaining > 0:
        width = min(remaining, CHUNK)
        remaining -= width
        context = name if part == 1 else "%s-part%d" % (name, part)
        target = following if remaining == 0 else "%s-part%d" % (name, part + 1)
        blocks.append("\n  %s:" % context)
        blocks.append("    - match: '.{1,%d}'\n      scope: %s\n      set: %s" % (width, scope, target))
        blocks.append("    - match: '$'\n      pop: true")
        part += 1
    return blocks


def orn_identifier_contexts(name: str, old: list[Field], scopes: FieldScopes, following: str) -> list[str]:
    """Columns 163-187 of ORN: filler in CWR 2.2, V-ISAN and ISAN in CWR 2.1."""
    old_scopes = FieldScopes(scopes.records, scopes.previous)
    first = old[0]
    blocks = [
        "\n  %s:\n    # CWR 2.2: filler (the identifiers moved to 302-348). Also matches an empty CWR 2.1 V-ISAN." % name,
        "    - match: '[ 0]{25}'\n      scope: meta.field.filler.cwr\n      set: %s" % following,
        "    # CWR 2.1: V-ISAN Version, ISAN, Episode and Check Digit",
        "    - match: '.{1,%d}'\n      scope: %s\n      set: orn-v21-%d" % (first.size, old_scopes.next(first), old[1].start),
        "    - match: '$'\n      pop: true",
    ]
    for index, field in enumerate(old[1:], 1):
        target = "orn-v21-%d" % old[index + 1].start if index + 1 < len(old) else following
        blocks += field_contexts("orn-v21-%d" % field.start, field, old_scopes.next(field), target)
    scopes.previous = None
    return blocks


def build(layouts: Layouts) -> str:
    # Records that share a layout (SPU and OPU, or NWR, REV, ISW and EXC) share one chain.
    # A record that renames fields of the layout it reuses (SOC) gets a chain of its own, so
    # that its scopes carry its own field names.
    groups: dict[str, list[str]] = {}
    owners: dict[str, str] = {}
    for record in layouts.record_types():
        version = layouts.latest_version(record)
        group = record if layouts.renames(record, version) else layouts.owner(record, version)
        groups.setdefault(group, []).append(record)
        owners[group] = layouts.owner(record, version)

    def kind(group: str) -> str:
        if group in CONTROL:
            return "control"
        return "transaction" if TRANSACTION & set(groups[group]) else "detail"

    main, contexts = [HEADER], []
    for group in sorted(groups, key=lambda g: (["control", "transaction", "detail"].index(kind(g)), g)):
        owner = owners[group]
        fields = layouts.latest(groups[group][0])
        prefix = (group if len(groups[group]) > 1 else groups[group][0]).lower().replace("_", "-")
        type_scope = RECORD_TYPE_SCOPE[kind(group)]

        main.append("    - match: '^(?:%s)'" % "|".join(groups[group]))
        main.append("      scope: meta.field.record-type.cwr %s" % type_scope)
        main.append("      push: [%s-record, %s-%d]" % (prefix, prefix, fields[1].start))
        contexts.append("\n  %s-record:\n    - meta_scope: meta.record.%s.cwr\n    - match: ''\n      pop: true" % (prefix, kind(group)))

        scopes = FieldScopes(groups[group], family(type_scope))
        rest = fields[1:]
        for index, field in enumerate(rest):
            name = "%s-%d" % (prefix, field.start)
            following = "%s-%d" % (prefix, rest[index + 1].start) if index + 1 < len(rest) else "line-end"
            if owner == "ORN" and field.start == ORN_V21_FIRST:
                old = [f for f in layouts.fields("ORN", "CWR21") if ORN_V21_FIRST <= f.start < ORN_V21_END]
                contexts += orn_identifier_contexts(name, old, scopes, following)
            else:
                contexts += field_contexts(name, field, scopes.next(field), following)

    contexts.append("\n  line-end:\n    - match: '$'\n      pop: true")
    return "\n".join(main + contexts) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as handle:
        handle.write(build(Layouts(sys.argv[1])))
