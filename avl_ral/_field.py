# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

from typing import Any

import systemrdl.node
from cocotb.handle import LogicObject

from ._node import substitute


class Field(systemrdl.node.FieldNode):

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        reset = self.get_property("reset")
        sw = self.get_property("sw").name.upper()
        hw = self.get_property("hw").name.upper()

        _str_ = ""
        _str_ += f"\t\tField: {self.inst_name:<16}\n"
        _str_ += f"\t\t\t{'Bits':<16}: [{self.high}:{self.low}]\n"
        _str_ += f"\t\t\t{'Reset':<16}: {reset}\n"
        _str_ += f"\t\t\t{'SW Access':<16}: {sw}\n"
        _str_ += f"\t\t\t{'HW Access':<16}: {hw}\n"

        hdl = self._hdl_()
        if hdl is not None:
            # A value with X or Z has no integer, so is shown as it is
            try:
                value = hex(self.peek())
            except ValueError:
                value = str(hdl.value)
            _str_ += f"\t\t\t{'Current Value':<16}: {value}\n"

        return _str_

    def _extract_(self, value : int) -> int:
        """
        Extract the value of the field from a value

        :param value: The value to extract from
        :type value: int
        :return: The extracted value
        :rtype: int
        """
        return (value & self.bitmask) >> self.low

    def _replace_(self, original : int , value : int) -> int:
        """
        Replace field in original value

        :param original: Original value
        :type original: int
        :param value: Replace value
        :type value: int
        :return: The full value after replacing
        :rtype: int
        """

        masked_value = value & ((1 << self.width)-1)
        v = original & ~self.bitmask
        v |= (masked_value << self.low)
        return v

    @property
    def bitmask(self) -> int:
        """
        Get the bitmask of the field

        :return: The bitmask of the field
        :rtype: int
        """
        mask = (1 << self.width) - 1
        return mask << self.low

    def _hdl_(self) -> LogicObject | None:
        """
        Get the HDL handle assigned to the field

        :return: The HDL handle, None if not assigned
        :rtype: LogicObject | None
        """
        return getattr(self.inst, "cocotb_hdl_handles", {}).get(self.get_path())

    def assign_hdl(self, hdl : LogicObject) -> None:
        """
        Assign a HDL handle to the field

        :param hdl: The HDL handle to assign
        :type hdl: LogicObject
        :return: None
        """

        # The elements of an array share inst, so the handle is kept by path
        if not hasattr(self.inst, "cocotb_hdl_handles"):
            self.inst.cocotb_hdl_handles = {}
        self.inst.cocotb_hdl_handles[self.get_path()] = hdl

    def peek(self) -> int | None:
        """
        Peek value of field directly from HDL handle

        :return: The value of the field, None if no HDL handle is assigned
        :rtype: int | None
        """

        hdl = self._hdl_()
        return int(hdl.value) if hdl is not None else None

    def poke(self, value: Any) -> None:
        """
        Poke value of field directly to HDL handle

        Without a HDL handle the field is not poked

        :param value: The value to poke
        :type value: Any
        :return: None
        """
        hdl = self._hdl_()
        if hdl is not None:
            hdl.value = int(value)

    async def read(self) -> int:
        """
        Read the value of the field, by a read of its register

        :return: The value of the field
        :rtype: int
        """

        rdval = await self.parent.read()
        return self._extract_(rdval)

    async def write(self, value : int) -> None:
        """
        Write the value of the field, by a read-modify-write of its register

        A register software cannot read is not read: its other fields are written as 0

        :param value: The value to write
        :type value: int
        :return: None
        """

        rdval = await self.parent.read() if self.parent.has_sw_readable else 0
        wrval = self._replace_(rdval, value)
        await self.parent.write(wrval)

# Monkey Patch
substitute(systemrdl.node.FieldNode, Field)

__all__ = ["Field"]
