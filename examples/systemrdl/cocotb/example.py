# Copyright 2024 Apheleia
#
# Description:
# Apheleia attributes example


import avl
import avl_ral
import cocotb
import glob
from cocotb.triggers import RisingEdge, Timer
from systemrdl.node import FieldNode, RegNode


class example_env(avl.Env):

    def __init__(self, name : str, parent : avl.Component | None) -> None:
        """
        Initialize the example environment with a simple memory model and an x86 QEMU agent.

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

        # Connect all field to HDL variables
        fields = self.ral.find_by_name(name="*", types=FieldNode)
        for f in fields:
            f.assign_hdl(getattr(self.hdl, f.inst_name))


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
        print("Find by name / address test: PASS")

        # Run off
        print(self.ral)
        await Timer(1000, unit="ns")
        self.drop_objection()

@cocotb.test
async def test(dut):

    avl.Factory.set_variable("env.hdl", dut)
    e = example_env("env", None)
    await e.start()

