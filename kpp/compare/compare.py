# The cases whose results differ between the runs of two programs: compare.py [--names FILE] SHOWN A... -- B...
# A line of a case is alike where a run of A gave a text that a run of B gave too. What varies between B's own runs (the
# order of threads, hashes of addresses, seeds taken from the time) is alike also where its size and its sum are.
# SHOWN: how many of the cases are printed; FILE gets the names of all, for run.py to run them again (@FILE).
import re, sys


def read(path):
    cases = {}
    with open(path, errors='replace') as f:
        for line in f:
            name, _, text = line.rstrip('\n').partition('\t')
            cases.setdefault(name, []).append(text)
    return cases


arguments, names_file = sys.argv[1:], None
if arguments[0] == '--names':
    names_file, arguments = arguments[1], arguments[2:]
shown, split = int(arguments[0]), arguments.index('--')
runs = [read(p) for p in arguments[1:split]], [read(p) for p in arguments[split + 1:]]


def loose(line):
    """What of a line does not depend on the order of its numbers: the text before the hash, the sum."""
    m = re.match(r'^(.*?\d+) [0-9a-f]{12} \[.*?\](?: sum ([^\s)]+))?$', line)
    return (m.group(1), float(m.group(2) or 0)) if m else (line, 0.0)


def alike(x, y):
    """x and y: the texts of a line in the runs of A and in those of B. None: the same numbers in another order."""
    if set(x) & set(y):
        return True
    (p, s), others = loose(x[0]), [loose(t) for t in y]
    if len({q for q, _ in others}) > 1:
        return True  # (even the sizes or the words of B vary)
    q, t = others[0]
    spread = max(u for _, u in others) - min(u for _, u in others)
    if p != q or p == x[0]:
        return False
    if len(set(y)) > 1 and abs(s - t) <= 1e-4 * max(1.0, abs(t)) + 3 * spread:
        return True
    return None if s and abs(s - t) <= 2e-6 * max(1.0, abs(t)) else False


def lines(cases, name):
    return [c[name] for c in cases if name in c] or [['(missing)']]


a, b = runs[0][0], runs[1][0]
differ, order, varying = [], [], 0
for name in list(b) + [n for n in a if n not in b]:
    x, y = lines(runs[0], name), lines(runs[1], name)
    varying += any(run != y[0] for run in y)
    found, reordered = [], False
    for i in range(max(map(len, x + y))):
        s, t = [run[i] if i < len(run) else '(none)' for run in x], [run[i] if i < len(run) else '(none)' for run in y]
        same = alike(s, t)
        reordered |= same is None
        if same is False:
            found.append((s[0], t[0]))
    if found:
        differ.append((name, found))
    elif reordered:
        order.append(name)
errors = sum(any(t.startswith('EXCEPTION') for t in v) for v in b.values())
crashes = [sum(v[0].startswith('CRASH') for v in x.values()) for x in (a, b)]
print('%d cases, %d differ;' % (len(b), len(differ)),
      'exceptions in the second: %d, crashes: %d and %d;' % (errors, *crashes),
      '%d vary between the runs of the second' % varying)
for name, found in differ[:shown]:
    print('--', name[:200])
    for s, t in found[:2]:
        print('   kpp', s[:230])
        print('   c++', t[:230])
if order:
    print('== the same sizes and sums, other numbers: %d: %s' % (len(order), '; '.join(sorted(order))[:1500]))
if names_file:
    with open(names_file, 'w') as f:
        f.writelines(name + '\n' for name in [n for n, _ in differ] + order)
