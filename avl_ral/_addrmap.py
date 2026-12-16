# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

import systemrdl.node

from ._node import children_str, substitute


class AddrMap(systemrdl.node.AddrmapNode):

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        return f"AddrMap: {self.inst_name:<16}\n" + children_str(self)



# Monkey Patch
substitute(systemrdl.node.AddrmapNode, AddrMap)

__all__ = ["AddrMap"]
