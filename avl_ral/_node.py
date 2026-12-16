# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

import systemrdl.node
import systemrdl.walker


def substitute(base : type, cls : type) -> None:
    """
    Make systemrdl build cls wherever it would build base

    :param base: The systemrdl node class to replace
    :type base: type
    :param cls: The subclass of base to build in its place
    :type cls: type
    :return: None
    """
    setattr(systemrdl.node, base.__name__, cls)

    # From systemrdl-compiler 1.33 a walker finds the callbacks of a node by its exact class
    for table in ("_ENTER_CALLBACK_NAMES", "_EXIT_CALLBACK_NAMES"):
        names = getattr(systemrdl.walker, table, None)
        if names is not None and base in names:
            names[cls] = names[base]

__all__ = ["substitute"]
