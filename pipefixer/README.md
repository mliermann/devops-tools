# pipefixer.py

A tool to modify Gitlab CI YML configs.

## Requirements
* Python (2.7 or 3.x)

## Usage
Invoke as follows:
```
Usage: usage string here

Options:
  --version             show program's version number and exit
  -h, --help            show this help message and exit
  -i INFILE, --infile=INFILE
                        input file
  -o OUTFILE, --outfile=OUTFILE
                        output file
```
Regex-based transformation to apply to input file is currently hardcoded for one specific purpose; use this script as a
basis for creating a more general script to parse and manipulate Maven commands in CI config files, perhaps.