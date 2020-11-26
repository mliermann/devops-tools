# Documentation for svccreate.py

## Description
This is a tool, written in Python, that creates Kubernetes deployment files (in YAML format) based on a service manifest
file in CSV format and an environment file.

It also contains a nice example of an ArgumentParser-based command line interface with a rich description.

## Requirements
You will need the following:
* Python (2.7 or 3.x) and its standard library
* a CSV formatted file listing services you wish to deploy. The file needs to be formatted as follows:
```
 ServiceName;ImageName;ImageTag;DbServer;DbName;JAVA_HEAP_MAX;JAVA_META_MAX;JAVA_STACK_MAX
```
 e.g. `carbon-relay-ng;raintank/carbon-relay-ng;develop;;;768;192;10`
* a file listing environment variables, formatted like a Windows INI file, like so:
```
[develop]
AWS_ACCOUNT_ID:99999999999
AWS_ACCESS_KEY_ID:thishasbeenredacted
AWS_SECRET_ACCESS_KEY:thishasalsobeenredacted
AWS_ACTION:create
AWS_VERSION:1.14
AWS_DNS:dev.playsafesa.com
AWS_JSON:key-playsafe-dev.json
AWS_PROJECT_ID:develop
ASW_CLUSTER_TYPE:r5.2xlarge
AWS_ZONES:eu-west-3a,eu-west-3b,eu-west-3c
AWS_REGION:eu-west-3
AWS_REG:registry.gitlab.com/playsafe/lithium
AWS_TAG:develop
[staging]
AWS_ACCOUNT_ID:99999999999
AWS_ACCESS_KEY_ID:thishasbeenredacted
AWS_SECRET_ACCESS_KEY:thishasalsobeenredacted
AWS_ACTION:create
AWS_VERSION:1.14
AWS_DNS:playsafesa.com
AWS_JSON:key-playsafe-dev.json
AWS_PROJECT_ID:staging
ASW_CLUSTER_TYPE:r5.2xlarge
AWS_ZONES:eu-west-3a,eu-west-3b,eu-west-3c
AWS_REGION:eu-west-3
AWS_REG:registry.gitlab.com/playsafe/lithium
AWS_TAG:staging
```
Each namespace forms its own named section; if the namespace specified on the command-line is not present in this file,
the script will terminate with an error.

## Usage
```
python svccreate.py -h
usage: svccreate.py [-h] [-c ENVFILE] [-s SVCFILE] [-n SVCNAMESPACE] [-v] [-t]
                    [-d SVCDESTPATH]

A tool to generate K8S deployment files from an environment specification file & a service manifest.
Environment specification is an INI-format file that holds environment variables.
Service manifest is a CSV file with headers and eight columns:
 * ServiceName
 * ImageNameName
 * ImageTag
 * DbServer (optional)
 * DbName (optional)
 * JAVA_HEAP_MAX
 * JAVA_META_MAX
 * JAVA_STACK_MAX

 made with love, coffee, and Python.

optional arguments:
  -h, --help            show this help message and exit
  -c ENVFILE, --config ENVFILE
                        environment variables source file (default: .env)
  -s SVCFILE, --svcfile SVCFILE
                        service details source file (default: svcfile)
  -n SVCNAMESPACE, --namespace SVCNAMESPACE
                        namespace / project ID to use (default: develop)
  -v, --verbose         verbose mode (default: off)
  -t, --test            testing mode ON (default: off)
  -d SVCDESTPATH, --destination SVCDESTPATH
                   destination path for created templates (default: services)
  -T BASETEMPLATE, --template BASETEMPLATE
                        base template to use (default: svctemplate.yml)
```
For example, to process service manifest file `devservices.csv` and environment file `dev.env` and create output templates
at filesystem location `/home/kubernetes/develop`, use the following command:
```
./svccreate.py -c dev.env -s devservices.csv -d /home/kubernetes/develop 
```

## Notes, caveats, improvements
* add the option to push generated deployment configuration files to Git


## Version history
* version 1.0 - February 2020 - first production version
* version 1.1 - February 2020 - removed EnvVarName field from input CSV file and from code
* version 1.2 - February 2020 - made base template a command-line parameter rather than hardcoded
* version 1.3 - February 2020 - allowed --namespace parameter to override namespace from environment definition file
* version 1.4 - February 2020 - implemented support for unified environment definition file in ConfigParser / .ini file format
 

