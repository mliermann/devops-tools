# certchecker.py / certchecker2.py

Utility to retrieve & return SSL certificate expiry details, intended for use with a monitoring system such as Nagios or
Zabbix.

## Requirements
* Python (2.7+ or 3.x)

## Usage
Invoke the utility as follows:
```
Usage: certchecker [options]

Options:
  -h, --help            show this help message and exit
  -H HOSTNAME, --host=HOSTNAME
                        host to query
  -v, --verbose         verbose mode
  -d MINDAYS, --days=MINDAYS
                        minimum days cert should be valid
  -o OUTFORMAT, --output-format=OUTFORMAT
                        output format for check result
```
Available options for the `-o` parameter are `detail`, `time`, or `result`.
Invoking without specifying the `-o` parameter checks that the SSL certificate used by the domain being checked is valid
for at least another 30 days:
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com
Cert valid for at least 30 more days
```
This is the same as invoking with `-o detail`:
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com -o detail
Cert valid for at least 30 more days
```
Invoking with `-o time` returns a numeric value showing how many days the certificate used remains valid:
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com -o time
60
```
Invoked with `-o result`, the utility returns either `OK` if the certificate is valid for at least another 30 days,
`WARNING` if it will expire in under 30 days, and `CRITICAL` if it has expired:
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com -o result
OK
```
Passing the `-d` parameter along with `-o result` will allow you to specify a desired validity period other than 30 days, 
for example:
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com -o result -d 75
WARNING
```
```
msl@msl-mintbox:~/Scripts/devops-tools/certchecker$ python certchecker.py -H www.google.com -o time
60
```
Because we specify desired validity of 75 days and the cert is only valid for another 60 days, `WARNING` is returned.

Logs are written to **certchecker.log**.

## Variants
Script variant `certchecker2.py` does not make use of the Python `logging` module to work around issues encountered with
some Zabbix images - use this variant in use cases where `certchecker.py` fails to work due to Python library errors.
