# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Register Abstraction Component

from collections.abc import Awaitable, Callable, Iterable
from fnmatch import fnmatchcase

import avl
from peakrdl_ipxact import IPXACTImporter
from systemrdl import RDLCompileError, RDLCompiler
from systemrdl.component import Addrmap
from systemrdl.node import AddressableNode, FieldNode, Node, RegNode, RootNode

from . import _shadow


class RAL(avl.Component):
    def __init__(self, name : str, parent : avl.Component | None) -> None:
        """
        Initialize the register abstraction layer, with no address maps loaded.

        :param name: The name of the component.
        :type name: str
        :param parent: The parent component in the AVL hierarchy.
        :type parent: avl.Component
        :return: None
        """
        super().__init__(name, parent)

        self._rdlc_ : RDLCompiler = RDLCompiler()
        """SystemRDL Compiler"""

        self._addrmaps_ : dict[str, RootNode] = {}
        """The elaborated address maps, by name"""

    def __str__(self) -> str:
        """
        Custom String Formatting

        :return: The formatted string
        :rtype: str
        """

        _str_ = ""
        for addrmap in self._addrmaps_.values():
            _str_ += str(addrmap.children()[0])

        return _str_

    def _default_addrmaps_(self, addrmaps : Iterable[Node] | None) -> Iterable[Node]:
        """
        Get the address maps to work on

        :param addrmaps: The address maps given, or None
        :type addrmaps: Iterable[Node] | None
        :return: The address maps given, every address map if None
        :rtype: Iterable[Node]
        """
        if addrmaps is None:
            return self._addrmaps_.values()

        return addrmaps

    def _assign_addrmaps_(self) -> None:
        """
        Assign the address maps to the component

        :return: None
        """

        addrmaps = {name : comp for name, comp in self._rdlc_.root.comp_defs.items() if isinstance(comp, Addrmap)}

        # An address map instantiated in another is part of that map, not a map of its own
        nested = set()
        pending = list(addrmaps.values())
        while pending:
            for child in pending.pop().children:
                if isinstance(child, Addrmap):
                    nested.add(id(child.original_def))
                    pending.append(child)

        # A map already elaborated is kept, with its callbacks
        for name, comp in addrmaps.items():
            if name not in self._addrmaps_ and id(comp) not in nested:
                self._addrmaps_[name] = self._rdlc_.elaborate(name)

                # For a register to log through the RAL
                self._addrmaps_[name].ral = self

    def _load_rdl_(self, path : str) -> None:
        """
        Load the RAL definition from RDL file

        :param path: The path to the RAL definition file
        :type path: str
        :return: None
        """
        try:
            self._rdlc_.compile_file(path)
        except RDLCompileError as e:
            self.fatal(f"RDL Compilation failed: {e}")

        self._assign_addrmaps_()

    def _load_ipxact_(self, path : str) -> None:
        """
        Load the RAL definition from IPXACT XML

        :param path: The path to the XML definition file
        :type path: str
        :return: None
        """

        try:
            ipxact = IPXACTImporter(self._rdlc_)
            ipxact.import_file(path)
        except RDLCompileError as e:
            self.fatal(f"IPXACT Compilation failed: {e}")

        self._assign_addrmaps_()

    def load_definition(self, path : str) -> None:
        """
        Load the RAL definition from a file

        :param path: The path to the RAL definition file
        :type path: str
        :return: None
        """

        if path.endswith(".rdl"):
            self._load_rdl_(path)
        elif path.endswith(".xml"):
            self._load_ipxact_(path)
        else:
            self.fatal(f"Unsupported definition file type: {path}")

    def find_by_name(self, addrmaps : Iterable[RootNode] | None = None, name : str = "*", types : type | tuple[type, ...] | None = None) -> list[RegNode | FieldNode]:
        """
        Find a node by name

        A name with a "." is matched against the path of a node, any other against its name.
        An element of an array is named by its index, ARR[2]; without an index every element matches.

        :param addrmaps: The address maps to search, all by default
        :type addrmaps: Iterable[RootNode]
        :param name: The name to search for
        :type name: str
        :param types: The types to search for, registers and fields by default
        :type types: type | tuple[type, ...]
        :return: The found nodes
        :rtype: list[RegNode | FieldNode]
        """

        addrmaps = self._default_addrmaps_(addrmaps)

        if types is None:
            types = (RegNode, FieldNode)

        # Each node with its name, with and without array indices
        nodes = []
        for addrmap in addrmaps:
            for node in addrmap.descendants(unroll=True):
                if isinstance(node, types):
                    if "." in name:
                        names = (node.get_rel_path(addrmap), node.get_rel_path(addrmap, array_suffix=""))
                    else:
                        names = (node.get_path_segment(), node.inst_name)
                    nodes.append((node, names))

        # A "[" is an array index where that matches, and otherwise opens a set of characters
        matches = []
        for pattern in (name.replace("[", "[[]"), name):
            matches = [node for node, names in nodes if any(fnmatchcase(n, pattern) for n in names)]
            if matches:
                break

        return matches

    def find_by_address(self, addrmaps : Iterable[RootNode] | None = None, address : int = 0, types : type | tuple[type, ...] | None = None) -> list[RegNode | FieldNode]:
        """
        Find a node by Address

        A search is a look-up, so is quick enough to call for every transaction on a bus

        :param addrmaps: The address maps to search, all by default
        :type addrmaps: Iterable[RootNode]
        :param address: The address to search for
        :type address: int
        :param types: The types to search for, registers and fields by default
        :type types: type | tuple[type, ...]
        :return: The found nodes
        :rtype: list[RegNode | FieldNode]
        """

        addrmaps = self._default_addrmaps_(addrmaps)

        if types is None:
            types = (RegNode, FieldNode)

        matches = []
        for addrmap in addrmaps:
            matches += [node for node in self._address_index_(addrmap).get(address, []) if isinstance(node, types)]

        return matches

    def _address_index_(self, addrmap : Node) -> dict[int, list[Node]]:
        """
        Get the nodes of an address map by address, a field at the address of its register

        The index is built on the first search of the address map, and kept with it

        :param addrmap: The address map to index
        :type addrmap: Node
        :return: The nodes at each address
        :rtype: dict[int, list[Node]]
        """

        index = getattr(addrmap, "_address_index_", None)
        if index is None:
            index = {}
            for node in addrmap.descendants(unroll=True):
                if isinstance(node, FieldNode):
                    index.setdefault(node.parent.absolute_address, []).append(node)
                elif isinstance(node, AddressableNode):
                    index.setdefault(node.absolute_address, []).append(node)
            addrmap._address_index_ = index

        return index

    def set_shadow(self, enable : bool | None = True, nodes : Iterable[Node] | None = None) -> None:
        """
        Turn the shadow on or off

        With the shadow on, a write of some of the fields of a register takes the fields not given
        from the value last written or read, in place of a read of the register

        A setting applies to a node and everything below it without a setting of its own.
        The shadow is off unless it is set

        The shadow cannot hold a field hardware changes, so a write that does not give one still reads
        the register. The first such write of a register gives a warning

        :param enable: True for on, False for off, None to go back to the setting of the node above
        :type enable: bool | None
        :param nodes: The address maps, register files or registers to set, every address map by default
        :type nodes: Iterable[Node]
        :return: None
        """

        nodes = self._default_addrmaps_(nodes)

        for node in nodes:
            if isinstance(node, RootNode):
                node = node.top
            _shadow.set_shadow(node, enable)


    def get_shadow(self, node : Node) -> bool:
        """
        Get whether the shadow is on for a node: its own setting, or that of the nearest node above with one

        :param node: The address map, register file or register
        :type node: Node
        :return: True if the shadow is on
        :rtype: bool
        """
        return _shadow.get_shadow(node)

    def reset_shadow(self, addrmaps : Iterable[RootNode] | None = None) -> None:
        """
        Return the shadow of every register to its reset value. Call it when the hardware is reset

        :param addrmaps: The address maps to reset, all by default
        :type addrmaps: Iterable[RootNode]
        :return: None
        """

        addrmaps = self._default_addrmaps_(addrmaps)

        for addrmap in addrmaps:
            _shadow.get_values(addrmap).clear()

    def assign_callbacks(self, addrmaps : Iterable[RootNode] | None = None, read : Callable[[int], Awaitable[int]] | None = None, write : Callable[[int, int], Awaitable[None]] | None = None) -> None:
        """
        Assign callbacks to the RAL

        Only the address maps loaded at the time of the call are assigned

        :param addrmaps: The address maps to assign callbacks to, all by default
        :type addrmaps: Iterable[RootNode]
        :param read: The read callback, given the address
        :type read: Callable[[int], Awaitable[int]]
        :param write: The write callback, given the address and the value
        :type write: Callable[[int, int], Awaitable[None]]
        :return: None
        """

        addrmaps = self._default_addrmaps_(addrmaps)

        for addrmap in addrmaps:
            if read is not None:
                addrmap.read_callback = read
            if write is not None:
                addrmap.write_callback = write

__all__ = ["RAL"]
