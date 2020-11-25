# Repository of tools & scripts used by the PSSA DevOps team

## Overview
Contains utilities written in Python, shell script and others for various purposes.

Please maintain structure of this repo within the following parameters:
* each utility to be located in its own sub-directory, but **not** implemented as a Git submodule
* place a README file in valid Markdown in each subdirectory describing the utility in detail
* where possible, create a `requirements.txt` file for use with `pip` for each utility
* keep this document up to date with a one-line description of each utility in this repository

## The utilities
The following tools are hosted in this repository:
* **assetshrinker**: script to do GZIP compression of files with specified extension, keeping original extension; created
as part of a deployment pipeline to serve GZ-compressed web content from a cloud storage bucket
* **domainchecker**: Python utility to retrieve a variety of information about a DNS domain - written to help monitor
DNS registration expiry dates & alert of impending domain expiry or other issues
* **esquery**: written to make running queries against Elasticsearch from Nagios or Zabbix less wildly painful; essentially
a Elasticsearch data source for Nagios or Zabbix
 