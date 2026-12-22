#!/usr/bin/env python3
"""Compare candidate leaf layouts using Git tree sizes, without reading file contents.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
import argparse
from pathlib import Path
from struct import Struct
from subprocess import check_output


PAGE = 4096
LEAF_HEADER = 64
SLOT = 4
FILE = Struct("<6Q3I2H")    # ID, version, size, times, block, count, type, protection, flags, tail size
NAME = Struct("<QQHH")     # parent ID, object ID, name length, flags
UUID_NAME = Struct("<16s16sHH")
SAMPLE = (1, 2, 4, 8, 16)  # illustrative property payloads, in bytes


def round_up(n, unit):
    return (n + unit - 1) // unit * unit


def attribute_bytes(lengths, header, alignment, tail_alignment=4):
    """Round each header + value, then round the entire property list once."""
    used = sum(round_up(header + n, alignment) for n in lengths)
    return round_up(used, tail_alignment)


def leaf_pages(records):
    """Greedy bulk load, no record crosses a page. Excludes internal tree nodes."""
    pages = remaining = 0
    for size in records:
        charge = SLOT + round_up(size, 4)
        if charge > PAGE - LEAF_HEADER:
            raise ValueError("record does not fit in one leaf")
        if charge > remaining:
            pages += 1
            remaining = PAGE - LEAF_HEADER
        remaining -= charge
    return pages


def regular_files(repo, revision):
    tree = check_output(["git", "-C", str(repo), "ls-tree", "-rlz", revision])
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        info, name = entry.split(b"\t", 1)
        mode, _, _, size = info.split()
        if mode in (b"100644", b"100755"):
            yield name, int(size)


def allocation(files, cutoff, attributes=0, file_record=FILE, name_record=NAME):
    # Keep the packing order fixed across all candidate key widths.
    objects = leaf_pages(file_record.size + attributes + (n if n <= cutoff else 0)
                         for _, n in files)
    names = leaf_pages(name_record.size + len(path.rsplit(b"/", 1)[-1]) for path, _ in files)
    data = sum(round_up(n, PAGE) // PAGE for _, n in files if n > cutoff)
    return objects, names, data


def report(title, files):
    print(f"\n{title}: {len(files)} paths, {sum(n for _, n in files)} content bytes")
    print("inline limit (B) | nonempty inline | object leaves | name leaves | data pages | total KiB")
    for limit in (0, 128, 256, 512, 1024, 2048):
        counts = allocation(files, limit)
        print(limit, sum(0 < n <= limit for _, n in files), *counts,
              sum(counts) * PAGE // 1024, sep=" | ")


def identity_report(files):
    print("\nDirect IDs in name and object records, no attributes or inline content")
    print("ID B | version B | block count | prefix B | HELLO.C B | objects/leaf | object leaves | name leaves | leaf KiB")
    # Omit the 32-bit block count only when length determines the allocation.
    layouts = [
        (8, 8, "stored", FILE, NAME),
        (16, 4, "stored", Struct("<16sI4Q3I2H"), UUID_NAME),
        (16, 8, "stored", Struct("<16sQ4Q3I2H"), UUID_NAME),
        (16, 4, "derived", Struct("<16sI4Q2I2H"), UUID_NAME),
        (16, 8, "derived", Struct("<16sQ4Q2I2H"), UUID_NAME),
    ]
    for oid, rev, count, obj, name in layouts:
        prefix = round_up(obj.size, 4)
        example = 2 * SLOT + prefix + round_up(name.size + len(b"HELLO.C"), 4)
        capacity = (PAGE - LEAF_HEADER) // (prefix + SLOT)
        objects, names, _ = allocation(files, 0, file_record=obj, name_record=name)
        print(oid, rev, count, obj.size, example, capacity, objects, names,
              (objects + names) * PAGE // 1024, sep=" | ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trees", nargs="+", metavar="PATH@REV",
                        help="local Git repository and commit, e.g. .@HEAD")
    args = parser.parse_args()
    files = []
    for tree in args.trees:
        repo, sep, rev = tree.rpartition("@")
        if not sep or not repo or not rev or rev.startswith("-"):
            parser.error("expected PATH@REV")
        files.extend(regular_files(Path(repo), rev))
    report("All regular files", files)
    project = [(p, n) for p, n in files if not p.startswith(b".agents/")]
    report("Excluding top-level .agents/", project)
    print("\nSynthetic properties on every file, no inline content")
    print("header B | entry multiple B | list multiple B | tail B | records per leaf | object leaves")
    for header, entry, group in ((0, 1, 4), (2, 1, 4), (4, 1, 4), (4, 4, 4),
                                 (4, 8, 4), (4, 16, 4), (4, 1, 16)):
        tail = attribute_bytes(SAMPLE if header else (), header, entry, group)
        capacity = (PAGE - LEAF_HEADER) // (SLOT + FILE.size + tail)
        print(header, entry, group, tail, capacity, allocation(files, 0, tail)[0], sep=" | ")
    identity_report(files)


if __name__ == "__main__":
    main()
