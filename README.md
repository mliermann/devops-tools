# Documentation for svccreate.py

## Description
This is a tool, written in Python 2.7, that creates Kubernetes deployment files (in YAML format) based on a service 
manifest file in CSV format and an environment file.

## Requirements
You will need the following:
* a CSV formatted file listing services you wish to deploy. The file needs to be formatted as follows:
```
 ServiceName;ImageName;ImageTag;DbServer;DbName;JAVA_HEAP_MAX;JAVA_META_MAX;JAVA_STACK_MAX
```
 e.g. `carbon-relay-ng;raintank/carbon-relay-ng;develop;;;768;192;10`
* a file listing environment variables, formatted like a Bash dotfile, like so:
~~~
export CREATE_DATE=`date +%Y-%m-%d`
export AWS_ACCOUNT_ID=651937603365
export AWS_ACCESS_KEY_ID=AKIAJ3LKDEAJZOCJJTYA
export AWS_SECRET_ACCESS_KEY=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
export AWS_ACTION=create
export AWS_VERSION=1.14
export AWS_DNS=dev.playsafesa.com
export AWS_JSON=key-playsafe-dev.json
export AWS_PROJECT_ID=develop
export ASW_CLUSTER_TYPE=r5.2xlarge
export AWS_ZONES=eu-west-3a,eu-west-3b,eu-west-3c
export AWS_REGION=eu-west-3
export AWS_REG=registry.gitlab.com/playsafe/lithium
export AWS_TAG=develop
~~~
* Python 2.7 and its standard library

## Usage
```
python svccreate.py -h
usage: svccreate.py [-h] [-c ENVFILE] [-s SVCFILE] [-n SVCNAMESPACE] [-v] [-t]
                    [-d SVCDESTPATH]

A tool to generate K8S deployment files from an environment specification file & a service manifest.
Environment specification is a standard Bash dotfile that exports environment variables.
Service manifest is a CSV file with headers and nine columns:
 * ServiceName
 * ImageNameName
 * ImageTag
 * EnvVarName (possibly unused?)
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
* the `-n` command line parameter, which specifies namespace, is currently not used; namespace in deployment definition
is instead based on the `AWS_PROJECT_ID` environment variable - it may be desirable to allow this environment variable
to be overridden by spoecifying an optional namespace parameter
* base service template to use is currently hard coded - make this an optional command-line parameter in a future version
* add the option to push generated deployment configuration files to Git
* move from using a per-namespace environment file to a single ConfigParser format config file that has settings for 
multiple namespaces in the same file

## Version history
* version 1.0 - February 2020 - first production version
* version 1.1 - February 2020 - removed EnvVarName field from input CSV file and from code
 

