#!/usr/bin/env python3
"""Bank robbery results of tests/server/br-test.sh: per map, how the rounds ended (robbed,
robbers dead, lawmen dead, time, tie), and how often a safe was opened, the bag taken, and
the bag brought to the escape.
    tools/br_stats.py build/sgpx/brtest/<label> [more result folders]
"""
import collections
import pathlib
import re
import sys

OUTCOMES = ["robbed", "robbers dead", "lawmen dead", "time", "tie"]


def read(log):
    c = collections.Counter()
    for line in log.read_text(errors="replace").splitlines():
        m = re.search(r"BankRobbery: round \d+ (.+)$", line)
        if m:
            c[m.group(1).strip()] += 1
            c["rounds"] += 1
        elif "BankRobbery: safe" in line:
            c["safes"] += 1
        elif "BankRobbery: escaped" in line:
            c["escapes"] += 1
        elif re.search(r"Item: \d+ item_money", line):
            c["bags"] += 1
    return c


def main():
    for folder in sys.argv[1:]:
        print(folder)
        cols = ["rounds"] + OUTCOMES + ["safes", "bags", "escapes"]
        print("%-20s" % "map" + "".join("%13s" % c for c in cols))
        total = collections.Counter()
        for log in sorted(pathlib.Path(folder).glob("*/games.log")):
            c = read(log)
            total += c
            print("%-20s" % log.parent.name + "".join("%13d" % c[k] for k in cols))
        print("%-20s" % "all" + "".join("%13d" % total[k] for k in cols))
        if total["rounds"]:
            print("robbed in %.0f%% of the rounds, robbers won %.0f%%" % (
                100 * total["robbed"] / total["rounds"],
                100 * (total["robbed"] + total["lawmen dead"]) / total["rounds"]))


if __name__ == "__main__":
    main()
