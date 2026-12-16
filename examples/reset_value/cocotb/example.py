# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example
#
# Checking that a reset, applied in the middle of a test, returns every register to its reset value.
#
# The check is a front-door read of every register, so it covers the read path as well as the state.
# Reg.reset_value is the reset value of the register, built from the reset value of each field.
# Reg.reset_mask is the bits that have one: a field with no reset in the definition is not compared.

import avl
import cocotb
from cocotb.triggers import RisingEdge
from systemrdl.node import RegNode

import avl_ral


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        super().__init__(name, parent)

        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl")

        self.ral = avl_ral.RAL("ral", self)
        self.ral.load_definition("simple.rdl")
        self.ral.assign_callbacks(read=self.read, write=self.write)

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

    async def check_reset(self) -> None:
        """Read every register and compare it with its reset value"""
        for reg in self.ral.find_by_name(types=RegNode):
            rdata = await reg.read()
            assert rdata & reg.reset_mask == reg.reset_value, \
                f"{reg.get_path()} read {rdata:#010x} after reset, expected {reg.reset_value:#010x}"

    async def run_phase(self):

        self.raise_objection()

        cocotb.start_soon(self.clock(self.hdl.clk, 100))
        await self.async_reset(self.hdl.rst_n, 100, active_high=False)

        # The reset value of a register comes from the definition
        chan = self.ral.find_by_name(name="CHAN[0]")[0]
        assert chan.reset_value == 0x0080
        assert chan.reset_mask == 0xffff
        assert [f.reset_value for f in chan.fields()] == [0x80, 0x00]

        # After the first reset
        await self.check_reset()
        self.info("Reset values after power-on reset : PASS")

        # Move every register software can write away from its reset value
        regs = [reg for reg in self.ral.find_by_name(types=RegNode) if reg.has_sw_writable]
        for reg in regs:
            await reg.write(~reg.reset_value & reg.reset_mask)
        for reg in regs:
            assert await reg.read() != reg.reset_value, f"{reg.get_path()} did not change"
        self.info(f"{len(regs)} registers moved off reset      : PASS")

        # Reset in the middle of the test, and every register is back
        await self.async_reset(self.hdl.rst_n, 100, active_high=False)
        await self.check_reset()
        self.info("Reset values after mid-test reset : PASS")

        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()
