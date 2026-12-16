# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

import systemrdl.node

from ._node import substitute


class RegFile(systemrdl.node.RegfileNode):

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        _str_ = ""
        _str_ += f"RegFile: {self.get_path_segment():<16}\n"

        # Add in all children, each element of an array
        for f in self.children(unroll=True):
            _str_ += str(f)

        return _str_


# Monkey Patch
substitute(systemrdl.node.RegfileNode, RegFile)

__all__ = ["RegFile"]
