# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

from typing import Any

import systemrdl.node

from ._node import substitute


class Reg(systemrdl.node.RegNode):

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        accesswidth = self.get_property("accesswidth")
        regwidth = self.get_property("regwidth")
        shared = self.get_property("shared")

        # Pulling bits and name
        _str_ = ""
        _str_ += f"\tRegister: {self.get_path_segment():<16}\n"
        _str_ += f"\t\t{'Address':<16}: 0x{self.absolute_address:08x}\n"
        _str_ += f"\t\t{'Access Width':<16}: {accesswidth}\n"
        _str_ += f"\t\t{'Register Width':<16}: {regwidth}\n"
        _str_ += f"\t\t{'Shared':<16}: {shared}\n"

        # Add in all fields
        for f in self.children():
            _str_ += str(f)

        return _str_


    def get_root(self) -> systemrdl.node.Node:
        """
        Get the root of the register, where the callbacks are assigned

        :return: The root of the register
        :rtype: systemrdl.node.Node
        """
        if not hasattr(self, "_root_"):
            curr = self
            while curr.parent is not None:
                curr = curr.parent

            self._root_ = curr

        return self._root_

    @property
    def reset_value(self) -> int:
        """
        Get the reset value of the register, from the reset value of each field

        A field without a reset value is 0, and is not in reset_mask

        :return: The reset value of the register
        :rtype: int
        """
        value = 0
        for f in self.fields():
            if f.reset_value is not None:
                value = f._replace_(value, f.reset_value)

        return value

    @property
    def reset_mask(self) -> int:
        """
        Get the bits of the register that have a reset value

        :return: The bitmask of the fields with a reset value
        :rtype: int
        """
        mask = 0
        for f in self.fields():
            if f.reset_value is not None:
                mask |= f.bitmask

        return mask

    def peek(self) -> int:
        """
        Peek value of register directly from the HDL handles of its fields

        A field without a HDL handle reads as 0

        :return: The value of the register
        :rtype: int
        """

        value = 0
        for f in self.children():
            v = f.peek()
            if v:
                value |= v << f.low

        return value

    def poke(self, value: Any) -> None:
        """
        Poke value of register directly to the HDL handles of its fields

        A field without a HDL handle is not poked

        :param value: The value to poke
        :type value: Any
        :return: None
        """

        for f in self.children():
            v = f._extract_(value)
            f.poke(v)

    async def read(self) -> int:
        """
        Read the value of the register

        :return: The value of the register
        :rtype: int
        """
        root = self.get_root()

        if not hasattr(root, "read_callback"):
            raise RuntimeError(f"{self.get_path()} has no read callback")

        return await root.read_callback(self.absolute_address)

    async def write(self, value : int) -> None:
        """
        Write the value of the register

        :param value: The value to write
        :type value: int
        :return: None
        """

        root = self.get_root()

        if not hasattr(root, "write_callback"):
            raise RuntimeError(f"{self.get_path()} has no write callback")

        await root.write_callback(self.absolute_address, value)

    async def read_fields(self) -> dict[str, int]:
        """
        Read the value of every field, by one read of the register

        :return: The value of each field, by name
        :rtype: dict[str, int]
        """

        value = await self.read()
        return {f.inst_name : f._extract_(value) for f in self.fields()}

    async def write_fields(self, **values : int) -> None:
        """
        Write the value of one or more fields, by one read-modify-write of the register

        The fields not given keep their value. The register is not read when every field software
        can write is given, or when software cannot read it: the fields not given are then written as 0

        A read-modify-write is refused, with ValueError, where it would do more than keep the fields
        not given: where a read changes a field of the register (onread), or where the write back of
        a field not given changes it (onwrite). Give every field software can write, so there is no read

        :param values: The value to write to each field, by name
        :type values: int
        :return: None
        """

        fields = {f.inst_name : f for f in self.fields()}

        unknown = [name for name in values if name not in fields]
        if unknown:
            raise ValueError(f"{self.get_path()} has no field {', '.join(unknown)}")

        # The fields to keep, which takes a read
        keep = [f for f in fields.values() if f.is_sw_writable and f.inst_name not in values]

        value = 0
        if keep and self.has_sw_readable:
            onread = [f for f in fields.values() if f.is_sw_readable and f.get_property("onread") is not None]
            onwrite = [f for f in keep if f.get_property("onwrite") is not None]
            if onread or onwrite:
                effects = [f"{f.inst_name} (onread = {f.get_property('onread').name})" for f in onread]
                effects += [f"{f.inst_name} (onwrite = {f.get_property('onwrite').name})" for f in onwrite]
                raise ValueError(
                    f"{self.get_path()}: a write of {', '.join(values)} alone is a read-modify-write, which would change {', '.join(effects)}. "
                    f"Give {', '.join(f.inst_name for f in keep)} as well, so the register is not read"
                )

            value = await self.read()

        for name, v in values.items():
            value = fields[name]._replace_(value, v)

        await self.write(value)


# Monkey Patch
substitute(systemrdl.node.RegNode, Reg)

__all__ = ["Reg"]
