# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example
#
# Writing a field without a read of its register: the shadow.
#
# A write of some of the fields of a register has to keep the fields not given. By default they are
# read from the hardware, a read and a write on the bus. With the shadow on they are taken from the
# value the RAL last wrote or read: one write, and no read. On a slow bus that is half the time.
#
# The shadow is off unless it is turned on, for everything, for an address map, or for one register.
#
# It is only right for a field that nothing but software changes. AVL-RAL knows which those are from
# the definition, and reads the register as before when a write has to keep any other field:
#
# - only software changes it (hw = r)           : held in the shadow, no read
# - a write of 1 clears it (onwrite = woclr)    : written as 0, which leaves it as it is, no read
# - hardware changes it (hw = rw, a counter...) : not held, the register is read
#
# So turning the shadow on is always safe. How much it saves depends on the registers.

import avl
import cocotb
from cocotb.triggers import RisingEdge
from systemrdl.node import AddrmapNode

import avl_ral


class counting_ral(avl_ral.RAL):
    """A RAL that counts its warnings, so the example can check them"""

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        super().__init__(name, parent)

        self.warnings = 0

    def warning(self, msg : str, group : str | None = None) -> None:
        self.warnings += 1
        super().warning(msg, group)


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        super().__init__(name, parent)

        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl")

        self.ral = counting_ral("ral", self)
        self.ral.load_definition("shadow.rdl")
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

        await RisingEdge(self.hdl.clk)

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
        cmd = self.ral.find_by_name(name="CMD")[0]
        events = self.ral.find_by_name(name="EVENTS")[0]
        irq = self.ral.find_by_name(name="IRQ")[0]
        afe = self.ral.find_by_name(name="AFE", types=AddrmapNode)[0]
        trim0 = self.ral.find_by_name(name="TRIM0")[0]
        trim1 = self.ral.find_by_name(name="TRIM1")[0]

        # ---------------------------------------------------------
        # 1. The shadow is off: a write of one field is a read and a write
        # ---------------------------------------------------------
        await config.write_fields(EN=1)
        assert self.accesses() == (1, 1)
        self.info("Shadow off, one field           : 1 read,  1 write")

        # ---------------------------------------------------------
        # 2. The shadow is on for everything: one write, no read
        # ---------------------------------------------------------
        self.ral.set_shadow()

        await config.write_fields(MODE=5)
        await self.ral.find_by_name(name="GAIN")[0].write(0x40)
        await trim0.write_fields(FINE=3)
        assert self.accesses() == (0, 3)
        self.info("Shadow on, three fields         : 0 reads, 3 writes")

        # The fields not given were kept
        assert await config.read_fields() == {"EN" : 1, "MODE" : 5, "GAIN" : 0x40}
        assert await trim0.read_fields() == {"COARSE" : 0, "FINE" : 3}
        self.accesses()

        # ---------------------------------------------------------
        # 3. Fields hardware changes: the shadow cannot be right, so the register is read
        # ---------------------------------------------------------

        # Run a command. Every field is given, so there is nothing to keep
        await cmd.write_fields(START=1, SPEED=2)
        assert self.accesses() == (0, 1)

        # Hardware has cleared START. A shadow would still hold the 1 that was written, and a write
        # of SPEED alone would write it back: a second command nobody asked for. START is read,
        # and the first time that happens for a register there is a warning in the log
        await cmd.write_fields(SPEED=3)
        assert self.accesses() == (1, 1)
        assert await cmd.read_fields() == {"START" : 0, "SPEED" : 3}
        assert self.ral.warnings == 1
        self.info("Field hardware clears, kept     : 1 read,  1 write, 1 warning")

        # The same again: the register is read again, and the warning is not repeated
        self.accesses()
        await cmd.write_fields(SPEED=4)
        assert self.accesses() == (1, 1)
        assert self.ral.warnings == 1
        self.info("The same again                  : 1 read,  1 write, no warning")

        # Hardware has counted the command. A shadow would still hold the count of 0 from reset,
        # and a write of LIMIT alone would write it back: the count lost. COUNT is read
        self.accesses()
        await events.write_fields(LIMIT=0x10)
        assert self.accesses() == (1, 1)
        assert await events.read_fields() == {"COUNT" : 1, "LIMIT" : 0x10}
        assert self.ral.warnings == 2
        self.info("Field hardware counts, kept     : 1 read,  1 write, 1 warning")

        # Give the field hardware changes, and there is nothing to read
        self.accesses()
        await events.write_fields(COUNT=0, LIMIT=0x20)
        assert self.accesses() == (0, 1)

        # ---------------------------------------------------------
        # 4. A field a write of 1 clears: hardware sets it, yet there is no need to know its value
        # ---------------------------------------------------------

        # The command raised DONE. Raise OVERFLOW as well
        self.hdl.OVERFLOW.value = 1
        await RisingEdge(self.hdl.clk)

        # Clear DONE alone. OVERFLOW is written as 0, which leaves it as it is, whatever it is
        await irq.write_fields(DONE=1)
        assert self.accesses() == (0, 1)
        assert await irq.read_fields() == {"DONE" : 0, "OVERFLOW" : 1}
        self.info("Write 1 to clear, one field     : 0 reads, 1 write")

        # ---------------------------------------------------------
        # 5. On or off for an address map, or for one register
        # ---------------------------------------------------------

        # Off for one register, on for the rest
        self.ral.set_shadow(False, [config])
        self.accesses()
        await config.write_fields(EN=0)
        await trim0.write_fields(COARSE=1)
        assert self.accesses() == (1, 2)

        # None goes back to the setting above
        self.ral.set_shadow(None, [config])
        await config.write_fields(EN=1)
        assert self.accesses() == (0, 1)

        # On for one address map inside the address map, off for the rest
        self.ral.set_shadow(False)
        self.ral.set_shadow(True, [afe])
        await trim1.write_fields(FINE=7)
        await config.write_fields(MODE=2)
        assert self.accesses() == (1, 2)

        # On for one register, off for the rest
        self.ral.set_shadow(None, [afe])
        self.ral.set_shadow(True, [trim0])
        await trim0.write_fields(FINE=9)
        await trim1.write_fields(FINE=9)
        assert self.accesses() == (1, 2)
        assert [self.ral.get_shadow(node) for node in (config, afe, trim0, trim1)] == [False, False, True, False]
        self.info("Per address map and per register: PASS")

        # ---------------------------------------------------------
        # 6. A reset of the hardware: tell the shadow
        # ---------------------------------------------------------
        self.ral.set_shadow()
        self.ral.set_shadow(None, [trim0])

        await self.async_reset(self.hdl.rst_n, 100, active_high=False)
        self.ral.reset_shadow()

        # MODE and GAIN are kept at their reset values, not at the values written before the reset
        self.accesses()
        await config.write_fields(EN=1)
        assert self.accesses() == (0, 1)
        assert await config.read_fields() == {"EN" : 1, "MODE" : 0, "GAIN" : 0x80}
        self.info("After a reset                   : 0 reads, 1 write")

        # ---------------------------------------------------------
        # 7. A write that does not come through the RAL: the shadow has not seen it
        # ---------------------------------------------------------

        # Something else writes CONFIG: an address and a value on the bus
        await self.write(0x000, 0x2003)

        # A read through the RAL brings the shadow up to date
        await config.read()

        self.accesses()
        await config.write_fields(EN=0)
        assert self.accesses() == (0, 1)
        assert await config.read_fields() == {"EN" : 0, "MODE" : 1, "GAIN" : 0x20}
        self.info("After a write from elsewhere    : 0 reads, 1 write")

        # One warning for each of the two registers with a field hardware changes, and no more
        assert self.ral.warnings == 2

        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()
