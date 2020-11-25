# README for esquery.py

## Purpose
This script is intended for use in a monitoring system such as Nagios or Zabbix.
It carries out a query against Elasticsearch, using the REST API, and returns a count of results for that query.
It supports both plain connections and authenticated connections (via SSL client cert authentication) and offers multiple
different queries:
* single term
* single term by date range
* compound AND with date range
* compound OR with date range
* compound NOT with date range

## Requirements
* Python (2.7 or 3.x)
* Requests library for Python
* for authenticated connections, a valid client certificate and matching key

Use the command `pip install -r requirements.txt` to install needed Python libraries. 

## Usage
The plugin has various sub-commands, as illustrated in the usage messages below.
    
    msl@msl-mintbox:~/Scripts/devops-tools/esquery$ python esquery.py -h
    usage: esquery.py [-h] [-v] [-S] [-c SSLCERTPATH] [-C SSLCERTBASENAME]
                      [-u ESURL] [-p ESPORT] [-i ESINDEX] [-n ESNAMESPACE]
                      [-D]
                      {simple,simple_date,complex_and,complex_and_date,complex_or,complex_or_date,complex_not,complex_not_date}
                      ...

    positional arguments:
    {simple,simple_date,complex_and,complex_and_date,complex_or,complex_or_date,complex_not,complex_not_date}

    optional arguments:
    -h, --help            show this help message and exit
    -v, --verbose         verbose mode
    -S, --ssl             use SSL for ES API call
    -u ESURL, --url ESURL
                          URL of Elasticsearch instance
    -p ESPORT, --port ESPORT
                          ES cluster port
    -i ESINDEX, --index ESINDEX
                          ES index to query
    -n ESNAMESPACE, --namespace ESNAMESPACE
                          namespace to query
    -D, --debug           debug mode

    ssl:
    -c SSLCERTPATH, --certpath SSLCERTPATH
                        path to client SSL certificate
    -C SSLCERTBASENAME, --certname SSLCERTBASENAME
                        base name of client SSL certificate

Usage for simple queries:

    msl@msl-mintbox:~/Scripts/devops-tools/esquery$ python esquery-new.py simple -h
    usage: esquery-new.py simple [-h] [-f ESFIELDONE] [-q ESQUERYONE]

    optional arguments:
    -h, --help            show this help message and exit
    -f ESFIELDONE, --field ESFIELDONE
                        field to search against
    -q ESQUERYONE, --query ESQUERYONE
                        query string
                        
Simple query with date range filter:

    msl@msl-mintbox:~/Scripts/devops-tools/esquery$ python esquery-new.py simple_date -h
    usage: esquery-new.py simple_date [-h] [-f ESFIELDONE] [-q ESQUERYONE]
                                  [-d ESDAYSBACK]

    optional arguments:
    -h, --help            show this help message and exit
    -f ESFIELDONE, --field ESFIELDONE
                        field to search against
    -q ESQUERYONE, --query ESQUERYONE
                        query string
    -d ESDAYSBACK, --days-back ESDAYSBACK
                        days back to query

Compound AND query:

    msl@msl-mintbox:~/Scripts/devops-tools/esquery$ python esquery-new.py complex_and -h
    usage: esquery-new.py complex_and [-h] [-f ESFIELDONE] [-q ESQUERYONE]
                                  [-F ESFIELDTWO] [-Q ESQUERYTWO]

    optional arguments:
    -h, --help            show this help message and exit
    -f ESFIELDONE, --fieldone ESFIELDONE
                        field to search against
    -q ESQUERYONE, --queryone ESQUERYONE
                        query string
    -F ESFIELDTWO, --fieldtwo ESFIELDTWO
                        field to search against
    -Q ESQUERYTWO, --querytwo ESQUERYTWO
                        query string

Compound AND query with date range filter:

    msl@msl-mintbox:~/Scripts/devops-tools/esquery$ python esquery-new.py complex_and_date -h
    usage: esquery-new.py complex_and_date [-h] [-f ESFIELDONE] [-q ESQUERYONE]
                                       [-F ESFIELDTWO] [-Q ESQUERYTWO]
                                       [-d ESDAYSBACK]

    optional arguments:
    -h, --help            show this help message and exit
    -f ESFIELDONE, --fieldone ESFIELDONE
                        field to search against
    -q ESQUERYONE, --queryone ESQUERYONE
                        query string
    -F ESFIELDTWO, --fieldtwo ESFIELDTWO
                        field to search against
    -Q ESQUERYTWO, --querytwo ESQUERYTWO
                        query string
    -d ESDAYSBACK, --days-back ESDAYSBACK
                        days back to query

Compound NOT and OR queries have the same usage details as above, and exist in both date-range-filtered and unfiltered 
variants.

#### Examples of use

Query the Elasticsearch server `elasticman` on port `9200`, searching in index `logdata` for records where `loglevel` is `INFO`:

    ./esquery-new.py -u elasticman -p 9200 -i logdata simple -f loglevel -q INFO
    
The above query, but with SSL client authentication using the certificate `mycert.crt` in directory `/home/ssl`:

    ./esquery-new.py -u elasticman -p 9200 -i logdata -S -c /home/ssl -C mycert simple -f loglevel -q INFO
    
Same query as above, but restricting results to records from the last 7 days:

    ./esquery-new.py -u elasticman -p 9200 -i logdata -S -c /home/ssl -C mycert simple_date -f loglevel -q INFO -d 7
    
Search for records where `loglevel` is `INFO` and `usergroup` is `accounts`, with SSL client authentication:

    ./esquery-new.py -u elasticman -p 9200 -i logdata -S -c /home/ssl -C mycert complex_and -f loglevel -q INFO -F usergroup -Q accounts
    
Same search as above, but restricted to results from the past 7 days:

    ./esquery-new.py -u elasticman -p 9200 -i logdata -S -c /home/ssl -C mycert complex_and -f loglevel -q INFO -F usergroup -Q accounts -d 7
    
### Using this plugin in Zabbix

Zabbix appears to have an issue with excessively long command lines for external checks; the plugin returns incorrect
values unless wrapped in a script.

Included in this repo are two example wrapper scripts - `mailsent-1day.sh` and `mailsent-7d.sh` - that carry out checks
we use for monitoring email sending from the Lithium stack. Create similar wrapper scripts for any usage from Zabbix 
unless the command line is really short.

Make sure that wrapper scripts are executable (`chmod a+x`) and that they are owned by user `zabbix` 
(`chown zabbix:root`), otherwise invocation from Zabbix will fail.

Do not use the `-D` (debug) or `-v` (verbose) options from Zabbix, or you will get strange results and monitoring errors.