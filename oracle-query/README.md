# oracle-query/readfeed.py

Contains `readfeed.py`, a script to consume Oracle XML-format data feed, parse data, and insert into Elasticsearch.Can
be used as the basis for monitoring plugins for Nagios or Zabbix, or as a Grafana data source.

## Requirements
* Python (2.7+ or 3.x)

## Usage
Invoke as follows:
```
usage: readfeed.py [-h] [-v] [-u DATAURL] [-a] [-P DATAPASS] [-e ESURL]
                   [-p ESPORT] [-c SSLCERT] [-k SSLKEY] [-i ESINDEX]

optional arguments:
  -h, --help            show this help message and exit
  -v, --verbose         verbose mode
  -u DATAURL, --url DATAURL
                        URL for data feed
  -a, --auth            use auth for data feed
  -P DATAPASS, --password DATAPASS
                        password for data feed
  -e ESURL, --esurl ESURL
                        URL of Elasticsearch instance
  -p ESPORT, --esport ESPORT
                        Elasticsearch port
  -c SSLCERT, --cert SSLCERT
                        SSL client cert for Elasticsearch
  -k SSLKEY, --key SSLKEY
                        key for above SSL cert
  -i ESINDEX, --index ESINDEX
                        index to write data to in ES
```