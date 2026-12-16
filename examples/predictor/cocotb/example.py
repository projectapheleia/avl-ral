# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example
#
# Following the registers from the bus, whoever drives it.
#
# A monitor watches the bus. Each transaction it sees is turned into field values by
# RAL.find_by_address(), and kept in a dictionary: the last value seen on the bus for each field.
# A checker or reference model can then ask what a field holds without a bus access, without a
# back-door path, and without knowing whether the test or something else wrote it.
#
# AVL-RAL does not predict the value of a register. This shows the few lines it takes to keep the
# values a test-bench needs, with the rules that suit its registers.

import avl
import cocotb
from cocotb.triggers import RisingEdge
from systemrdl.node import FieldNode

import avl_ral


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        super().__init__(name, parent)

        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl")

        self.ral = avl_ral.RAL("ral", self)
        self.ral.load_definition("simple.rdl")
        self.ral.assign_callbacks(read=self.read, write=self.write)

        # The last value seen on the bus for each field, by path
        self.seen : dict[str, int] = {}

        # Back-door handles, only to prove the values seen are the values in the hardware
        for f in self.ral.find_by_name(types=FieldNode):
            hdl = getattr(self.hdl, f.inst_name)
            for i in f.parent.current_idx or []:
                hdl = hdl[i]
            f.assign_hdl(hdl)

    async def read(self, addr : int) -> int:
        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 1
        self.hdl.addr.value = addr
        self.hdl.r_not_w.value = 1

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 0

        await RisingEdge(self.hdl.clk)
        return int(self.hdl.rdata.value)

    async def write(self, addr : int, value : int) -> None:
        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 1
        self.hdl.addr.value = addr
        self.hdl.wdata.value = value
        self.hdl.r_not_w.value = 0

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 0

    async def monitor(self) -> None:
        """Watch the bus, and pass on every transaction"""
        while True:
            await RisingEdge(self.hdl.clk)
            if self.hdl.valid.value == 1:
                addr = int(self.hdl.addr.value)
                if self.hdl.r_not_w.value == 1:
                    await RisingEdge(self.hdl.clk)
                    self.observe(addr, int(self.hdl.rdata.value))
                else:
                    self.observe(addr, int(self.hdl.wdata.value))

    def observe(self, addr : int, value : int) -> None:
        """Keep the value of each field of the register at an address"""
        for f in self.ral.find_by_address(address=addr, types=FieldNode):
            self.seen[f.get_path()] = (value & f.bitmask) >> f.low

    async def run_phase(self):

        self.raise_objection()

        cocotb.start_soon(self.clock(self.hdl.clk, 100))
        cocotb.start_soon(self.monitor())
        await self.async_reset(self.hdl.rst_n, 100, active_high=False)

        # Stimulus that knows nothing of the RAL: an address and a value on the bus
        await self.write(0x004, 0xcafe5501)
        await self.write(0x018, 0x00001234)
        await self.write(0x100, 0xdeadbeef)
        await RisingEdge(self.hdl.clk)

        # The checker knows what each field holds, without a bus access
        assert self.seen["simple_block.CONFIG.EN"] == 0x1
        assert self.seen["simple_block.CONFIG.PARAM0"] == 0x55
        assert self.seen["simple_block.CONFIG.PARAM1"] == 0xcafe
        assert self.seen["simple_block.CHAN[2].GAIN"] == 0x34
        assert self.seen["simple_block.CHAN[2].OFFSET"] == 0x12
        assert self.seen["simple_block.DEBUG.SCRATCH.PATTERN"] == 0xdeadbeef
        self.info("Writes from outside the RAL followed : PASS")

        # Accesses through the RAL are on the same bus, so are followed in the same way
        await self.ral.find_by_name(name="CHAN[0]")[0].write_fields(GAIN=0x7f, OFFSET=0x03)
        await self.ral.find_by_name(name="STATUS")[0].read()
        await RisingEdge(self.hdl.clk)
        assert self.seen["simple_block.CHAN[0].GAIN"] == 0x7f
        assert self.seen["simple_block.STATUS.READY"] == 0x0
        self.info("Accesses through the RAL followed    : PASS")

        # Every value seen is the value in the hardware
        for path, value in self.seen.items():
            f = self.ral.find_by_name(name=path)[0]
            assert f.peek() == value, f"{path} seen as {value:#x}, hardware holds {f.peek():#x}"
        self.info(f"{len(self.seen)} fields match the hardware         : PASS")

        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()
