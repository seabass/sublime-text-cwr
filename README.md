# CWR syntax for Sublime Text

Syntax highlighting for CISAC **Common Works Registration** files, versions 2.1 and 2.2
(`.V21` / `.V22`), in Sublime Text 4.

CWR files are fixed-width: every record is one line, and every field sits at a fixed
column. This package colors each field separately, so you can see where one ends and the
next begins without counting columns.

## Features

- **All CWR 2.1 and 2.2 record types**, including the 2.2-only `OPT`, `OWT` and `XRF`,
  and the `SOC` society extraction record of CWR Light. One syntax covers both versions;
  no need to pick one.
- **Record types stand out**: control records (`HDR`, `GRH`, `GRT`, `TRL`), transaction
  headers (`NWR`, `REV`, `ISW`, `EXC`, `AGR`, `ACK`, `SOC`) and detail records each get their own color.
- **Fields are colored by format**: text, numbers, dates and times, lookup codes and
  flags. Neighboring fields of the same format alternate colors.
- **Field names on demand**: put the caret on any value and press
  <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>Shift</kbd>+<kbd>P</kbd>
  (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>P</kbd> on macOS) to see which field it is,
  for example `meta.field.pr-ownership-share.cwr`.
- **Goto Symbol** (<kbd>Ctrl</kbd>+<kbd>R</kbd>) lists the work titles and agreement
  numbers in the file.
- **Safe editing defaults** for CWR files: word wrap is off, and trailing spaces are not
  trimmed on save, because in a fixed-width file they are data.

Transaction and record sequence numbers are dimmed (scoped as comments) so the data
is easier to read.

## Installation

### Package Control

Not yet listed. Until then, run `Package Control: Add Repository`, enter this
repository's URL, then run `Package Control: Install Package` and choose `CWR`.

### Manual

Clone this repository into your Sublime Text `Packages` folder
(`Preferences > Browse Packages…`) as `CWR`:

```
git clone https://github.com/seabass/sublime-text-cwr CWR
```

## Usage

Files ending in `.V21` or `.V22` open with the syntax automatically, as does any file
whose first line is a CWR `HDR` record. For other files, choose
`View > Syntax > CWR (Common Works Registration)`.

To change the editing defaults, open a CWR file and choose
`Preferences > Settings – Syntax Specific`.

### Large files

Sublime Text does not detect the syntax of files larger than 16 MB, so a large CWR file
opens as plain text. Either pick the syntax by hand from `View > Syntax`, or raise the limit
in `Preferences > Settings`:

```json
"syntax_detection_size_limit": 268435456
```

## Notes

- `ORN` columns 163–187 hold the V-ISAN and ISAN in CWR 2.1 and are filler in CWR 2.2.
  The syntax treats the range as filler when it is blank or zero, and as the 2.1 fields
  otherwise.
- Lines that do not start with a known record type are left unstyled, and a record that
  is cut short is styled as far as it goes. Nothing is flagged as an error.
- A tab character inside a record is shown one column wide, so the columns after it stay
  aligned.
- The syntax highlights; it does not validate. Use a CWR library such as
  [cwrphp](https://github.com/seabass/cwrphp) to check a file.

## Development

`CWR.sublime-syntax` is generated from the record definitions in
[seabass/cwrphp](https://github.com/seabass/cwrphp). With a checkout of cwrphp:

```
python tools/extract.py path/to/cwrphp records.json
python tools/build_syntax.py records.json CWR.sublime-syntax
python tools/make_syntax_test.py records.json sample.V22 syntax_test_cwr.V22
```

`syntax_test_cwr.V22` holds the syntax tests. Open it in Sublime Text and run
`Tools > Build` to check them.

Fields wider than 80 characters are matched in chunks, because Sublime Text crashes on
very large counted repetitions such as `.{1,640}`.

## License

[MIT](LICENSE)
