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


def children_str(node : systemrdl.node.Node) -> str:
    """
    Get the string of every child of a node, each element of an array

    :param node: The address map or register file
    :type node: systemrdl.node.Node
    :return: The formatted string
    :rtype: str
    """
    _str_ = ""
    for child in node.children(unroll=True):
        _str_ += str(child)

    return _str_

__all__ = ["substitute", "children_str"]
