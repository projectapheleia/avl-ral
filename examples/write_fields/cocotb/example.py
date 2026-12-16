# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example
#
# Writing several fields of a register in one access.
#
# A field write is a read-modify-write of its register, so writing N fields one at a time costs
# N reads and N writes. On a slow bus that matters. Reg.write_fields() writes any number of fields
# of a register with one read and one write, and Reg.read_fields() reads them all with one read.

import avl
import cocotb
from cocotb.triggers import RisingEdge

import avl_ral


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        super().__init__(name, parent)

        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl")

        self.ral = avl_ral.RAL("ral", self)
        self.ral.load_definition("simple.rdl")
        self.ral.assign_callbacks(read=self.read, write=self.write)

        # Count the accesses on the bus
        self.reads = 0
        self.writes = 0

    async def read(self, addr : int) -> int:
        self.reads += 1

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 1
        self.hdl.addr.value = addr
        self.hdl.r_not_w.value = 1

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 0

        await RisingEdge(self.hdl.clk)
        return int(self.hdl.rdata.value)

    async def write(self, addr : int, value : int) -> None:
        self.writes += 1

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 1
        self.hdl.addr.value = addr
        self.hdl.wdata.value = value
        self.hdl.r_not_w.value = 0

        await RisingEdge(self.hdl.clk)
        self.hdl.valid.value = 0

    def accesses(self) -> tuple[int, int]:
        """The reads and writes on the bus since the last call"""
        count = (self.reads, self.writes)
        self.reads = self.writes = 0
        return count

    async def run_phase(self):

        self.raise_objection()

        cocotb.start_soon(self.clock(self.hdl.clk, 100))
        await self.async_reset(self.hdl.rst_n, 100, active_high=False)

        config = self.ral.find_by_name(name="CONFIG")[0]

        # One field at a time: a read and a write of the register for every field
        await self.ral.find_by_name(name="*.CONFIG.EN")[0].write(1)
        await self.ral.find_by_name(name="*.CONFIG.PARAM0")[0].write(0x55)
        await self.ral.find_by_name(name="*.CONFIG.PARAM1")[0].write(0xcafe)
        assert self.accesses() == (3, 3)
        self.info("Field by field           : 3 reads, 3 writes")

        # Some of the fields: one read and one write, the other fields keep their value
        await config.write_fields(EN=0, PARAM1=0xbabe)
        assert self.accesses() == (1, 1)
        self.info("write_fields, two fields : 1 read,  1 write")

        # Every field: there is nothing to keep, so no read
        await config.write_fields(EN=1, PARAM0=0xaa, PARAM1=0xf00d)
        assert self.accesses() == (0, 1)
        self.info("write_fields, all fields : 0 reads, 1 write")

        # Every field back, by name, with one read
        fields = await config.read_fields()
        assert fields == {"EN" : 1, "PARAM0" : 0xaa, "PARAM1" : 0xf00d}
        assert self.accesses() == (1, 0)
        self.info(f"read_fields              : 1 read,  {fields}")

        # The same on each element of a register array
        for i, chan in enumerate(self.ral.find_by_name(name="CHAN")):
            await chan.write_fields(GAIN=0x40 + i, OFFSET=i)
        for i, chan in enumerate(self.ral.find_by_name(name="CHAN")):
            assert await chan.read_fields() == {"GAIN" : 0x40 + i, "OFFSET" : i}
        self.info("Register array           : PASS")

        # A field the register does not have is an error, not a silent no-op
        try:
            await config.write_fields(ENABLE=1)
        except ValueError as e:
            self.info(f"Unknown field            : {e}")
        else:
            raise AssertionError("an unknown field was accepted")

        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()
