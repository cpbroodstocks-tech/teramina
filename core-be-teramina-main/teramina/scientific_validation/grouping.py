"""Reproducible evaluation partitions without sharing a cycle across sets."""

def grouped_cycle_split(cycle_farms):
    cycle_ids = sorted(cycle_farms)
    farms = sorted(set(cycle_farms.values()))
    kind = "farm" if len(farms) >= 2 and "unknown" not in farms else "cycle"
    groups = farms if kind == "farm" else cycle_ids
    held_out = set(groups[-max(1, len(groups) // 5):])
    test = [cid for cid in cycle_ids if (cycle_farms[cid] if kind == "farm" else cid) in held_out]
    return kind, [cid for cid in cycle_ids if cid not in test], test
