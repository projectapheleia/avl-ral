# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component
#
# The shadow: the value the RAL last wrote to or read from each register.
#
# With the shadow on for a register, a write of some of its fields takes the fields not given
# from the shadow, in place of a read of the register.
#
# The setting and the values are kept on the root of the address map, by path, as the nodes of
# systemrdl are made new for every search.

import systemrdl.node


def get_root(node : systemrdl.node.Node) -> systemrdl.node.Node:
    """
    Get the root of a node

    :param node: The node
    :type node: systemrdl.node.Node
    :return: The root of the node
    :rtype: systemrdl.node.Node
    """
    curr = node
    while curr.parent is not None:
        curr = curr.parent

    return curr


def get_settings(node : systemrdl.node.Node) -> dict[str, bool]:
    """
    Get the shadow setting of each node that has one, by path

    :param node: Any node of the address map
    :type node: systemrdl.node.Node
    :return: The shadow settings
    :rtype: dict[str, bool]
    """
    root = get_root(node)
    if not hasattr(root, "shadow_settings"):
        root.shadow_settings = {}

    return root.shadow_settings


def get_values(node : systemrdl.node.Node) -> dict[str, tuple[int, int]]:
    """
    Get the shadow of each register that has one, by path: its value, and the bits of it that are known

    :param node: Any node of the address map
    :type node: systemrdl.node.Node
    :return: The shadow values
    :rtype: dict[str, tuple[int, int]]
    """
    root = get_root(node)
    if not hasattr(root, "shadow_values"):
        root.shadow_values = {}

    return root.shadow_values


def get_warned(node : systemrdl.node.Node) -> set[str]:
    """
    Get the registers that have had the warning that the shadow could not be used, by path

    :param node: Any node of the address map
    :type node: systemrdl.node.Node
    :return: The paths of the registers warned of
    :rtype: set[str]
    """
    root = get_root(node)
    if not hasattr(root, "shadow_warned"):
        root.shadow_warned = set()

    return root.shadow_warned


def set_shadow(node : systemrdl.node.Node, enable : bool | None) -> None:
    """
    Turn the shadow on or off for a node, and everything below it without a setting of its own

    :param node: The address map, register file or register
    :type node: systemrdl.node.Node
    :param enable: True for on, False for off, None to go back to the setting of the node above
    :type enable: bool | None
    :return: None
    """
    settings = get_settings(node)

    if enable is None:
        settings.pop(node.get_path(), None)
    else:
        settings[node.get_path()] = enable


def get_shadow(node : systemrdl.node.Node) -> bool:
    """
    Get whether the shadow is on for a node: its own setting, or that of the nearest node above with one

    :param node: The address map, register file or register
    :type node: systemrdl.node.Node
    :return: True if the shadow is on. It is off unless set
    :rtype: bool
    """
    settings = get_settings(node)

    curr = node
    while curr.parent is not None:
        if curr.get_path() in settings:
            return settings[curr.get_path()]
        curr = curr.parent

    return False


__all__ = ["get_root", "get_settings", "get_values", "get_warned", "set_shadow", "get_shadow"]
