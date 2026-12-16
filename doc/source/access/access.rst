Register / Field Access
=======================

Once the register definitions have been imported :doc:`avl_ral._ral.RAL </modules/avl_ral._ral>` provides two functions to locate registers and fields.

- :any:`RAL.find_by_name`

- :any:`RAL.find_by_address`

These functions return a list of Register and / or field objects that match the given criteria. Full path names (including "." separators) and / or wildcards (including "*") are supported.

A search by address is a look-up, so :any:`RAL.find_by_address` can be called for every transaction a monitor sees on a bus. \
The ``predictor`` example follows the value of every field this way, whoever drives the bus.

Each element of a register array is returned as a node of its own. An element is named by its index, ``ARR[2]`` or ``block.ARR[2]``; \
a name without an index matches every element.

Front-Door Access
-----------------

Front-door accesses are supported via callbacks supplied by the user.

These are assigned using the :any:`RAL.assign_callbacks` function. Only the address maps loaded at the time of the call are assigned, \
so load every definition first or assign again after a later :any:`RAL.load_definition`.

.. code-block:: python

        # Assign callbacks
        self.ral.assign_callbacks(read=self.read, write=self.write)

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


When performed on a register these callbacks are executed exactly as implemented.

When performed on a field accesses are performed on the parent register as read-modify-writes. \
This matches how software would implement a field specific update. A register software cannot read is not read: its other fields are written as 0.

Implementing front-door access via AVL-AXI or AVL-APB callbacks is trivial.

Several Fields In One Access
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Writing fields one at a time costs a read and a write of the register for each field. :any:`Reg.write_fields` writes any number of \
fields of a register with one read and one write, and :any:`Reg.read_fields` reads every field with one read.

.. code-block:: python

        config = self.ral.find_by_name(name="CONFIG")[0]

        # One read and one write: PARAM0 keeps its value
        await config.write_fields(EN=1, PARAM1=0xcafe)

        # Every field given: no read, one write
        await config.write_fields(EN=1, PARAM0=0x55, PARAM1=0xcafe)

        # One read: {"EN" : 1, "PARAM0" : 0x55, "PARAM1" : 0xcafe}
        fields = await config.read_fields()

A name that is not a field of the register raises ``ValueError``. See the ``write_fields`` example.

The register is not read when every field software can write is given, as there is then nothing to keep.

Fields With Side Effects
~~~~~~~~~~~~~~~~~~~~~~~~

A write of some of the fields of a register is a read-modify-write, and that is wrong where the register has:

- a field a read changes (``onread``): the read clears a count that has not been looked at

- a field a write changes (``onwrite``), that is not given: the write back of a 1 clears an interrupt that has not been handled

:any:`Reg.write_fields` and :any:`Field.write` refuse such a write with a ``ValueError`` that names the fields. \
Give every field software can write, so the register is not read.

.. code-block:: python

        # IRQ has two write-one-to-clear fields, DONE and ERR

        # Refused: the write back of ERR as it was read would clear it
        await irq.write_fields(DONE=1)

        # No read: DONE is cleared, and the 0 leaves ERR as it is
        await irq.write_fields(DONE=1, ERR=0)

See the ``side_effects`` example.

The Shadow
~~~~~~~~~~

A write of some of the fields of a register has to keep the fields not given. By default they are read from the hardware, \
a read and a write on the bus. With the shadow on they are taken from the value the RAL last wrote or read: one write, and no read.

The shadow is off unless it is turned on: for everything, for an address map or register file, or for one register. \
A setting applies to everything below it that has no setting of its own.

.. code-block:: python

        # On for every address map
        self.ral.set_shadow()

        # Off for one register
        self.ral.set_shadow(False, [config])

        # On for one address map inside the address map, and back to the setting above
        afe = self.ral.find_by_name(name="AFE", types=AddrmapNode)
        self.ral.set_shadow(True, afe)
        self.ral.set_shadow(None, afe)

        # One write, no read: MODE and GAIN are kept from the shadow
        await config.write_fields(EN=1)

The shadow is only right for a field that nothing but software changes, which AVL-RAL knows from the definition. \
Turning it on is safe for any register: a write that has to keep any other field reads the register, as it does with the shadow off. \
The first time a write of a register reads it to keep a field hardware changes, a warning says so, once for the register.

.. list-table::
   :header-rows: 1

   * - A field not given
     - With the shadow on
   * - Only software changes it (``hw = r``)
     - Kept from the shadow, no read
   * - A write of 0, or of 1, leaves it as it is (``onwrite = woclr``, ``woset``, ``wot``, ``wzc``, ``wzs``, ``wzt``)
     - Written with that value, no read
   * - Hardware changes it (``hw = w`` or ``rw``, a counter, ``hwset``, ``hwclr``, ``singlepulse``)
     - The register is read
   * - Its write is enabled by hardware (``swwe``, ``swwel``), or it has no reset value and has not been written or read
     - The register is read

The shadow starts as the reset value of each register, and follows every write and read made through the RAL, \
with the shadow on or off. Two things it cannot see, and has to be told:

- A reset of the hardware: call :any:`RAL.reset_shadow`.

- A write that does not come through the RAL: a read of the register through the RAL brings the shadow up to date.

See the ``shadow`` example, which counts the accesses on the bus for each of these.

Reset Values
~~~~~~~~~~~~

:any:`Reg.reset_value` is the reset value of a register, built from the reset value of each field in the definition, \
and :any:`Field.reset_value` that of one field. A field with no reset, or one reset from a signal, has no reset value: \
:any:`Reg.reset_mask` is the bits of the register that do.

A reset is checked by a front-door read of every register, which covers the read path as well as the state.

.. code-block:: python

        for reg in self.ral.find_by_name(types=RegNode):
            rdata = await reg.read()
            assert rdata & reg.reset_mask == reg.reset_value

See the ``reset_value`` example, which applies a reset in the middle of a test.

Back-Door Access
----------------

Back-door access are supported by :any:`Field.peek` and :any:`Field.poke` functions. Before these are able to \
be used the user must assign a HDL handle to the field, :any:`Field.assign_hdl` function. Each element of an array has a handle of its own.

Registers also support :any:`Reg.peek` and :any:`Reg.poke` functions, calling each child field's function for the given \
bit positions.

:any:`Reg.poke_fields` pokes the fields given, by name, and leaves the rest, and :any:`Reg.peek_fields` peeks every field by name. \
These match :any:`Reg.write_fields` and :any:`Reg.read_fields`, without an access on the bus.

.. code-block:: python

        config.poke_fields(EN=1, PARAM1=0x1234)

        # {"EN" : 1, "PARAM0" : 0, "PARAM1" : 0x1234}, None for a field without a HDL handle
        fields = config.peek_fields()

.. code-block:: python

        # Connect all field to HDL variables (assume HDL variables name match logical name),
        # an element of a register array to its element of the HDL array
        fields = self.ral.find_by_name(name="*", types=FieldNode)
        for f in fields:
            hdl = getattr(self.hdl, f.inst_name)
            for i in f.parent.current_idx or []:
                hdl = hdl[i]
            f.assign_hdl(hdl)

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
