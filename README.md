Check one saved MRZ data element by its check digit.

![Checks](https://github.com/bde-labs/mrz-check/actions/workflows/checks.yml/badge.svg) Python 3.9+ | Zero dependencies | MIT

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/mrz-check mrz-check samples/clean.txt
pipx install git+https://github.com/bde-labs/mrz-check
python3 -B -m mrz_check samples/clean.txt
```

```text
mrz 5207273
```

## What it checks

The input is one saved field with its check digit as the last character. The tool applies the Doc 9303 weights and compares the remainder with that digit. It accepts uppercase letters, digits, and `<` as filler. One trailing LF is allowed. Input is limited to 64 bytes, including that LF.

## Scope and non-goals

The tool does not read a travel document, check a date or a name, or use a ten's complement. It does not read standard input or validate a composite field. A path of `-` refers to a file named `-`.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
