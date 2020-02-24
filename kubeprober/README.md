README for kubeprober*.py
-------------------------

These are a set of check scripts, implemented in Python 2.7, for monitoring Kubernetes clusters from Zabbix.

Python library requirements:
----------------------------
* kubernetes (pip install kubernetes)
* all else from standard library

Script manifest:
----------------

* kubeprober-podrestarts.py:    return count of pod restart events for a specified namespace, or for all namespaces if not specified

Usage:  kubeprober-podrestarts.py -n (namespace)
        
        kubeprober-podrestarts.py
        
* kubeprober-eventwatch.py:     return count of scaling events in specified interval for a given namespace, or for last 10 minutes and all namespaces if invoked without parameters

Usage:  kubeprober-eventwatch.py -n (namespace) -t (time)

        kubeprober-eventwatch.py -n (namespace)
        
        kubeprober-eventwatch.py -t (time)
        
        kubeprober-eventwatch.py
        
* kubeprober.py:    the all-in-one Kubernetes information gatherer. Can retrieve the above plus a whole lot more. Documentation TBD.