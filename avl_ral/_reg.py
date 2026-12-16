# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

from typing import Any

import systemrdl.node
from systemrdl.rdltypes import OnReadType, OnWriteType

from . import _shadow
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
            self._root_ = _shadow.get_root(self)

        return self._root_

    def _shadow_holds_(self, f : systemrdl.node.FieldNode) -> bool:
        """
        Whether the shadow can hold the value of a field: only software changes it, by a plain write

        :param f: The field
        :type f: systemrdl.node.FieldNode
        :return: True if the field is held in the shadow
        :rtype: bool
        """
        if f.is_volatile:
            return False
        if f.get_property("onwrite") is not None:
            return False
        if f.get_property("swwe") or f.get_property("swwel"):
            return False

        return True

    def _shadow_no_effect_(self, f : systemrdl.node.FieldNode) -> int | None:
        """
        Get the value to write to a field that leaves it as it is, whatever it holds

        :param f: The field
        :type f: systemrdl.node.FieldNode
        :return: The value, None if every write changes the field or sets its value
        :rtype: int | None
        """
        onwrite = f.get_property("onwrite")

        # A write of 0 leaves the field as it is
        if onwrite in (OnWriteType.woset, OnWriteType.woclr, OnWriteType.wot):
            return 0

        # A write of 1 leaves the field as it is
        if onwrite in (OnWriteType.wzs, OnWriteType.wzc, OnWriteType.wzt):
            return f.bitmask >> f.low

        return None

    def _shadow_needs_read_(self) -> list[systemrdl.node.FieldNode]:
        """
        Get the fields of the register the shadow can never keep: a write that does not give one reads the register

        :return: The fields software can write that the shadow does not hold, and that no write leaves as they are
        :rtype: list[systemrdl.node.FieldNode]
        """
        fields = []
        for f in self.fields():
            if f.is_sw_writable and not self._shadow_holds_(f) and self._shadow_no_effect_(f) is None:
                fields.append(f)

        return fields

    def _shadow_warn_(self, keep : list[systemrdl.node.FieldNode]) -> None:
        """
        Warn, once for the register, that a write could not use the shadow as it has to keep a field hardware changes

        :param keep: The fields the write does not give
        :type keep: list[systemrdl.node.FieldNode]
        :return: None
        """
        needs_read = [f.inst_name for f in self._shadow_needs_read_()]
        names = ", ".join(f.inst_name for f in keep if f.inst_name in needs_read)

        warned = _shadow.get_warned(self)
        if names and self.get_path() not in warned:
            warned.add(self.get_path())
            self.get_root().ral.warning(f"Shadow is on for {self.get_path()}, but hardware changes {names}: a write that does not give {names} reads the register")

    def _shadow_get_(self) -> tuple[int, int]:
        """
        Get the shadow of the register, which starts as the reset value of the fields it can hold

        :return: The value, and the bits of it that are known
        :rtype: tuple[int, int]
        """
        values = _shadow.get_values(self)
        path = self.get_path()

        if path not in values:
            value = 0
            known = 0
            for f in self.fields():
                if self._shadow_holds_(f) and f.reset_value is not None:
                    value = f._replace_(value, f.reset_value)
                    known |= f.bitmask
            values[path] = (value, known)

        return values[path]

    def _shadow_read_(self, rdval : int) -> None:
        """
        Update the shadow of the register after a read

        :param rdval: The value read
        :type rdval: int
        :return: None
        """
        value, known = self._shadow_get_()

        for f in self.fields():
            if not self._shadow_holds_(f):
                continue

            if f.is_sw_readable:
                value = f._replace_(value, f._extract_(rdval))
                known |= f.bitmask

            # The read itself may change the field
            onread = f.get_property("onread")
            if onread == OnReadType.rclr:
                value = f._replace_(value, 0)
                known |= f.bitmask
            elif onread == OnReadType.rset:
                value = f._replace_(value, f.bitmask >> f.low)
                known |= f.bitmask
            elif onread is not None:
                known &= ~f.bitmask

        _shadow.get_values(self)[self.get_path()] = (value, known)

    def _shadow_write_(self, wrval : int) -> None:
        """
        Update the shadow of the register after a write

        :param wrval: The value written
        :type wrval: int
        :return: None
        """
        value, known = self._shadow_get_()

        for f in self.fields():
            if self._shadow_holds_(f) and f.is_sw_writable:
                value = f._replace_(value, f._extract_(wrval))
                known |= f.bitmask

        _shadow.get_values(self)[self.get_path()] = (value, known)

    def _shadow_keep_(self, keep : list[systemrdl.node.FieldNode]) -> int | None:
        """
        Get the value to write to the fields a write does not give, without a read of the register

        :param keep: The fields not given
        :type keep: list[systemrdl.node.FieldNode]
        :return: The value of the register with each field to keep, None if any of them needs a read
        :rtype: int | None
        """
        value, known = self._shadow_get_()

        wrval = 0
        for f in keep:
            no_effect = self._shadow_no_effect_(f)

            if no_effect is not None:
                wrval = f._replace_(wrval, no_effect)
            elif self._shadow_holds_(f) and (known & f.bitmask) == f.bitmask:
                wrval = f._replace_(wrval, f._extract_(value))
            else:
                return None

        return wrval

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

    def _fields_by_name_(self, names : list[str]) -> dict[str, systemrdl.node.FieldNode]:
        """
        Get the fields of the register by name, having checked the names given are fields of it

        :param names: The names to check
        :type names: list[str]
        :return: Every field of the register, by name
        :rtype: dict[str, systemrdl.node.FieldNode]
        """
        fields = {f.inst_name : f for f in self.fields()}

        unknown = [name for name in names if name not in fields]
        if unknown:
            raise ValueError(f"{self.get_path()} has no field {', '.join(unknown)}")

        return fields

    def peek_fields(self) -> dict[str, int | None]:
        """
        Peek the value of every field directly from its HDL handle

        :return: The value of each field, by name, None for a field without a HDL handle
        :rtype: dict[str, int | None]
        """
        return {f.inst_name : f.peek() for f in self.fields()}

    def poke_fields(self, **values : Any) -> None:
        """
        Poke the value of one or more fields directly to their HDL handles

        The fields not given are not poked, nor is a field without a HDL handle

        :param values: The value to poke to each field, by name
        :type values: Any
        :return: None
        """
        fields = self._fields_by_name_(list(values))

        for name, v in values.items():
            fields[name].poke(v)

    async def read(self) -> int:
        """
        Read the value of the register

        :return: The value of the register
        :rtype: int
        """
        root = self.get_root()

        if not hasattr(root, "read_callback"):
            raise RuntimeError(f"{self.get_path()} has no read callback")

        value = await root.read_callback(self.absolute_address)

        # Kept whether or not the shadow is on, so it is right when it is turned on
        self._shadow_read_(value)

        return value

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

        self._shadow_write_(value)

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

        With the shadow on (see :any:`RAL.set_shadow`) the fields not given are taken from the value
        last written or read, and the register is not read. A field hardware can change is not held
        in the shadow: a write that has to keep one reads the register, as it does with the shadow off

        :param values: The value to write to each field, by name
        :type values: int
        :return: None
        """

        fields = self._fields_by_name_(list(values))

        # The fields to keep, which takes a read
        keep = [f for f in fields.values() if f.is_sw_writable and f.inst_name not in values]

        value = None
        if not keep:
            value = 0
        elif _shadow.get_shadow(self):
            value = self._shadow_keep_(keep)
            if value is None:
                self._shadow_warn_(keep)

        # The fields to keep are not in the shadow, so are read
        if value is None and self.has_sw_readable:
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

        # Software cannot read the register
        if value is None:
            value = 0

        for name, v in values.items():
            value = fields[name]._replace_(value, v)

        await self.write(value)


# Monkey Patch
substitute(systemrdl.node.RegNode, Reg)

__all__ = ["Reg"]
