"""One place that keeps a file path inside the folder it is meant for.

A name that arrives from a request, an upload or a zip is joined to its folder here, resolved (so ".." and links are
followed) and refused unless the result is still inside that folder. A valid name gives the same path as os.path.join.
"""
import os


def inside(base, *parts):
    """The resolved path of parts joined under base. Raises ValueError when the result is not strictly inside base."""
    root = os.path.realpath(base)
    prefix = root.rstrip(os.sep) + os.sep
    full = os.path.realpath(os.path.join(root, *[str(p) for p in parts]))
    if not full.startswith(prefix):
        raise ValueError("That path is outside its folder")
    return full
