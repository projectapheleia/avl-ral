# Copyright 2024 Apheleia
#
# Description:
# Apheleia Verification Library (AVL) Register Abstraction Layer Example


import glob

import avl
import cocotb
from cocotb.triggers import RisingEdge, Timer
from systemrdl.node import FieldNode, RegNode

import avl_ral


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        """
        Initialize the example environment: load the register definition, assign the front-door callbacks and the HDL handles.

        :param name: The name of the environment.
        :type name: str
        :param parent: The parent component in the AVL hierarchy.
        :type parent: avl.Component
        :return: None
        """
        super().__init__(name, parent)

        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl")

        self.ral = avl_ral.RAL("ral", self)
        src_file = glob.glob("simple.*")[0]
        self.ral.load_definition(src_file)

        # Assign callbacks
        self.ral.assign_callbacks(read=self.read, write=self.write)

        # Connect all field to HDL variables, an element of a register array to its element of the HDL array
        fields = self.ral.find_by_name(name="*", types=FieldNode)
        for f in fields:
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
        self.hdl.addr.value = 0
        self.hdl.r_not_w.value = 0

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
        self.hdl.addr.value = 0
        self.hdl.wdata.value = 0
        self.hdl.r_not_w.value = 0

    async def run_phase(self):

        self.raise_objection()

        cocotb.start_soon(self.clock(self.hdl.clk, 100))

        cocotb.start_soon(self.async_reset(self.hdl.rst_n, 100, active_high=False))

        # Post reset value check
        await RisingEdge(self.hdl.rst_n)
        await RisingEdge(self.hdl.clk)

        for f in self.ral.find_by_name(name="*", types=FieldNode):
            if f.get_property("reset") is not None:
                assert f.peek() == f.get_property("reset"), f"{f.inst_name} reset check failed expected {f.get_property('reset')} got {f.peek()}"
        self.info("Post Reset Peek Test: PASS")

        # Field Poke / Peek Test
        for f in self.ral.find_by_name(name="*", types=FieldNode):
            f.poke(0x1)
            await RisingEdge(self.hdl.clk)
            assert f.peek() == 0x1, f"{f.inst_name} poke / peek failed expected 0x1 got {f.peek()}"
        self.info("Field Poke / Peek Test: PASS")

        # Register Poke / Peek Test
        for r in self.ral.find_by_name(name="*", types=RegNode):
            r.poke(0x0)
            await RisingEdge(self.hdl.clk)
            assert r.peek() == 0x0, f"{r.inst_name} poke / peek failed expected 0x0 got {r.peek()}"
        self.info("Register Poke / Peek Test: PASS")

        # Fields of a register by name: only the fields given are poked
        r = self.ral.find_by_name(name="CONFIG")[0]
        r.poke_fields(EN=1, PARAM1=0x1234)
        await RisingEdge(self.hdl.clk)
        assert r.peek_fields() == {"EN" : 1, "PARAM0" : 0, "PARAM1" : 0x1234}, f"{r.inst_name} poke / peek of fields failed got {r.peek_fields()}"
        self.info("Register Poke / Peek Fields Test: PASS")

        # Front-door write and read (register)
        r = self.ral.find_by_name(name="CONFIG")[0]
        await r.write(0xcafe5501)
        rdata = await r.read()
        assert rdata == 0xcafe5501, f"{r.inst_name} write and read failed"
        assert r.peek() == 0xcafe5501
        self.info("Register write / read Test: PASS")

        f = self.ral.find_by_name(name="PARAM1")[0]
        rdata = await f.read()
        assert rdata == 0xcafe
        await f.write(0xbabe)
        rdata = await f.read()
        assert rdata == 0xbabe
        rdata = await r.read()
        assert rdata == 0xbabe5501
        self.info("Field write / read Test: PASS")

        # Check find by name / offset
        r0 = self.ral.find_by_name(name="CONFIG")[0]
        r1 = self.ral.find_by_address(address=0x4)[0]
        assert r0.inst_name == r1.inst_name, f"{r0.inst_name} != {r1.inst_name}"
        f0 = self.ral.find_by_address(address=0x4, types=FieldNode)[0]
        assert f0.parent.inst_name == r0.inst_name
        self.info("Find by name / address test: PASS")

        # Register array : each element is a register of its own
        chans = self.ral.find_by_name(name="CHAN", types=RegNode)
        assert len(chans) == 4, f"expected 4 elements of CHAN got {len(chans)}"
        for i, r in enumerate(chans):
            assert r.absolute_address == 0x10 + 4*i
            await r.write(0x1110 + i)
        for i, r in enumerate(chans):
            rdata = await r.read()
            assert rdata == 0x1110 + i, f"{r.get_path()} write and read failed got {rdata:#x}"
            assert r.peek() == 0x1110 + i, f"{r.get_path()} peek failed got {r.peek():#x}"

        # An element by name, by path and by address
        r0 = self.ral.find_by_name(name="CHAN[2]")
        r1 = self.ral.find_by_name(name="*.CHAN[2]")
        r2 = self.ral.find_by_address(address=0x18, types=RegNode)
        assert len(r0) == len(r1) == len(r2) == 1
        assert r0[0].get_path() == r1[0].get_path() == r2[0].get_path()

        # A field of one element, front-door and back-door
        f = self.ral.find_by_name(name="*.CHAN[2].OFFSET")[0]
        await f.write(0xa5)
        await RisingEdge(self.hdl.clk)
        assert f.peek() == 0xa5
        assert [r.peek() for r in chans] == [0x1110, 0x1111, 0xa512, 0x1113]
        f.poke(0x5a)
        await RisingEdge(self.hdl.clk)
        rdata = await f.read()
        assert rdata == 0x5a
        self.info("Register array Test: PASS")

        # Nested address map
        r = self.ral.find_by_name(name="*.DEBUG.SCRATCH")
        assert len(r) == 1, f"expected DEBUG.SCRATCH once got {len(r)}"
        assert r[0].absolute_address == 0x100
        await r[0].write(0xdeadbeef)
        rdata = await r[0].read()
        assert rdata == 0xdeadbeef
        assert self.ral.find_by_name(name="PATTERN")[0].peek() == 0xdeadbeef
        self.info("Nested address map Test: PASS")

        # Run off
        print(self.ral)
        await Timer(1000, unit="ns")
        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()

