#!/usr/bin/python
"""
parsedotfile.py:    Python script to parse a Bash dot file
                    return dict representing exported environment variables
"""

INFILE=".env"
OK="OK"
ERR="ERR"

import pprint

def envParser(inFile):
    """
    parse dotfile inFile line by line, return Python dict or ERR
    :param inFile: Bash-style dotfile that exports env vars
    :return: ERR or dict
    """
    try:
        with open (inFile, 'r') as f:
            fileContent = f.readlines()
            f.close()
    except Exception, e:
        print "Could not read file %s: error %s" % (inFile, e)
        return ERR
    # set up empty dict to store parsed data
    envVars = {}
    # loop over fileContent
    for fileLine in fileContent:
        # check if line is a comment
        if fileLine.startswith("#"):
            # skip & ignore this line, it is a comment
            continue
        if fileLine.startswith("export") or fileLine.startswith("EXPORT"):
            # env var being exported, we must parse this line
            fileLine = fileLine.split(" ")[1]
            envVarName = fileLine.split("=")[0]
            envVarValue = fileLine.split("=")[1].rstrip("\n")
            envVars[envVarName] = envVarValue
    return envVars

# main
if __name__ == "__main__":
    pp = pprint.PrettyPrinter(indent=4)
    pp.pprint(envParser(INFILE))