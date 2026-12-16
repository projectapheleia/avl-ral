# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

import systemrdl.node

from ._node import children_str, substitute


class RegFile(systemrdl.node.RegfileNode):

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        return f"RegFile: {self.get_path_segment():<16}\n" + children_str(self)


# Monkey Patch
substitute(systemrdl.node.RegfileNode, RegFile)

__all__ = ["RegFile"]
