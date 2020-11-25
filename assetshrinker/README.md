# README for assetshrinker.py

## Overview
This utility is intended for use in a CI pipeline. It will perform GZIP compression of web assets matching a list of file
extensions, either overwriting the uncompressed source files or retaining the source files with a `.bak` file extension
added.

## Requirements
* Python 2.7+ for assetshrinker.py
* Python 3.x for assetshrinker3.py 

Other than targeting different major Python versions, the two scripts are identical.

## Usage
Invoke the utility as follows:
```
msl@msl-mintbox:~/Scripts/devops-tools/assetshrinker$ python2.7 assetshrinker.py -h
Usage: assetshrinker.py [options]

Options:
  -h, --help            show this help message and exit
  -v, --verbose         verbose mode
  -s SRCPATH, --srcpath=SRCPATH
                        path for files to compress (default: ~/foo)
  -d, --delete          delete source files after processing (default: False)
```
The only option you will need to supply in normal operation is `-s` to specify the source path. This should be an absolute
path, not a relative one - if it contains spaces, protect it in double quotes, e.g. `-s ""/path/to/my files/src"`

Errors and other information will be written to **assetshrinker.log**.

## Improvement roadmap
The following improvements to this tool are desirable & should be implemented:
* make output path a parameter rather than always writing to source location
* make file extension list a parameter rather than using the current hardcoded list 
(`["css", "ts", "js", "csv", "txt", "html"]`).