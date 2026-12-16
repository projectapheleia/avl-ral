# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example
#
# Writing a field of a register whose other fields change when they are read or written.
#
# A write of some of the fields of a register is a read-modify-write: the register is read, and
# the fields not given are written back as they were read. That is wrong for two kinds of field:
#
# - a field a read changes (onread)   : the read clears a count that nobody has looked at
# - a field a write changes (onwrite) : the write back of a 1 clears an interrupt nobody has handled
#
# AVL-RAL refuses such a write with a ValueError that names the fields, instead of doing the damage.
# The answer is always the same: give every field software can write, so there is nothing to read.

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
        self.ral.load_definition("side_effects.rdl")
        self.ral.assign_callbacks(read=self.read, write=self.write)

        # Back-door handles, to stand in for the hardware that sets an interrupt or counts an event
        for f in self.ral.find_by_name(types=FieldNode):
            f.assign_hdl(getattr(self.hdl, f.inst_name))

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

        await RisingEdge(self.hdl.clk)

    async def run_phase(self):

        self.raise_objection()

        cocotb.start_soon(self.clock(self.hdl.clk, 100))
        await self.async_reset(self.hdl.rst_n, 100, active_high=False)

        ctrl = self.ral.find_by_name(name="CTRL")[0]
        irq = self.ral.find_by_name(name="IRQ")[0]
        events = self.ral.find_by_name(name="EVENTS")[0]

        # ---------------------------------------------------------
        # 1. A plain register: a write of one field is a read-modify-write, and that is fine
        # ---------------------------------------------------------
        await ctrl.write_fields(EN=1, MODE=5)
        await ctrl.write_fields(EN=0)
        assert await ctrl.read_fields() == {"EN" : 0, "MODE" : 5}
        self.info("Plain register, one field written        : PASS")

        # ---------------------------------------------------------
        # 2. Interrupt status: a write of 1 clears the bit
        # ---------------------------------------------------------

        # The hardware raises both interrupts
        irq.poke(0b11)
        await RisingEdge(self.hdl.clk)

        # Clear DONE alone. A read-modify-write would read ERR as 1 and write that 1 back,
        # which clears ERR as well: an interrupt lost. It is refused
        try:
            await irq.write_fields(DONE=1)
        except ValueError as e:
            self.info(f"Refused: {e}")
        else:
            raise AssertionError("a read-modify-write of a write-one-to-clear register was allowed")
        assert irq.peek() == 0b11, "the refused write changed the register"

        # Give every field: a 0 leaves ERR as it is, and there is no read
        await irq.write_fields(DONE=1, ERR=0)
        assert await irq.read_fields() == {"DONE" : 0, "ERR" : 1}
        self.info("Interrupt status, DONE cleared, ERR kept : PASS")

        # ---------------------------------------------------------
        # 3. Event counter: a read clears the count
        # ---------------------------------------------------------

        # The hardware has counted 5 events
        self.ral.find_by_name(name="COUNT")[0].poke(5)
        await RisingEdge(self.hdl.clk)

        # Set LIMIT alone. A read-modify-write would read the register to keep STEP,
        # and that read clears COUNT: 5 events lost. It is refused, as is the write of a single field
        for attempt in (events.write_fields(LIMIT=0x20), self.ral.find_by_name(name="LIMIT")[0].write(0x20)):
            try:
                await attempt
            except ValueError as e:
                self.info(f"Refused: {e}")
            else:
                raise AssertionError("a read-modify-write of a clear-on-read register was allowed")

        # Give every field software can write. COUNT is read-only, so is not one of them
        await events.write_fields(LIMIT=0x20, STEP=2)

        # The count is still there for the test that wants it, and the read clears it
        assert await events.read_fields() == {"COUNT" : 5, "LIMIT" : 0x20, "STEP" : 2}
        assert await events.read_fields() == {"COUNT" : 0, "LIMIT" : 0x20, "STEP" : 2}
        self.info("Event counter, LIMIT set, COUNT kept     : PASS")

        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()
