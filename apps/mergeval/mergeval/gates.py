from .engine import invoke


def merged_commit(api, number):
    return invoke("merged_commit", api, number=number)


def snapshot(api, number, head):
    return invoke("snapshot", api, number=number, head=head)


def inputs(row):
    return {k: row[k] for k in ("head", "base", "candidate", "tree")}


def validated(api, row):
    return invoke("validated", api, row=row)
