Importing Register Definitions
==============================

.. inheritance-diagram:: avl_ral._ral.RAL
    :parts: 1


`SystemRDL <https://github.com/SystemRDL>`_
-------------------------------------------

AVL-RAL is based on `systemrdl <https://github.com/SystemRDL>`_. As such AVL-RAL can import register block definitions from the native systemrdl file format.

The `systemrdl-compiler <https://systemrdl-compiler.readthedocs.io/en/stable/index.html>`_ library is used under-the-hood, which has a complete implementation of the standard.

SystemRDL register definition files are identified by the .rdl file extension.

.. code-block:: python

        # Create AVL-RAL component
        self.ral = avl_ral.RAL("ral", self)

        # Import register block definitions
        self.ral.load_definition("./myregisters.rdl")


`IP-XACT <https://accellera.org/images/downloads/standards/ip-xact/IPXACT-2022_user_guide.pdf>`_
------------------------------------------------------------------------------------------------

AVL-RAL can also import from `IP-XACT <https://accellera.org/images/downloads/standards/ip-xact/IPXACT-2022_user_guide.pdf>`_ XML file format. These are identified by the .xml file extension.

The `peakrdl-ipxact <https://peakrdl-ipxact.readthedocs.io/en/latest/index.html>`_ library is used for this purpose.

.. code-block:: python

    # Create AVL-RAL component
    self.ral = avl_ral.RAL("ral", self)

    # Import register block definitions
    self.ral.load_definition("./myregisters.xml")


Visualizing
-----------

AVL-RAL has added helpful string representations for address maps, register files, registers and fields to help the user.

.. code-block:: python

    print(self.ral)

Results in:

.. code-block:: bash

    AddrMap: simple_block
            Register: STATUS
                    Address         : 0x00000000
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: READY
                            Bits            : [0:0]
                            Reset           : 0
                            SW Access       : R
                            HW Access       : W
                            Current Value   : 0x0
                    Field: ERROR_CODE
                            Bits            : [7:4]
                            Reset           : 0
                            SW Access       : R
                            HW Access       : W
                            Current Value   : 0x0
                    Field: INT_PEND
                            Bits            : [31:31]
                            Reset           : 0
                            SW Access       : R
                            HW Access       : W
                            Current Value   : 0x0
            Register: CONFIG
                    Address         : 0x00000004
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: EN
                            Bits            : [0:0]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x1
                    Field: PARAM0
                            Bits            : [15:8]
                            Reset           : 16
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x55
                    Field: PARAM1
                            Bits            : [31:16]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0xbabe
            Register: CHAN[0]
                    Address         : 0x00000010
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: GAIN
                            Bits            : [7:0]
                            Reset           : 128
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x10
                    Field: OFFSET
                            Bits            : [15:8]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x11
            Register: CHAN[1]
                    Address         : 0x00000014
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: GAIN
                            Bits            : [7:0]
                            Reset           : 128
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x11
                    Field: OFFSET
                            Bits            : [15:8]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x11
            Register: CHAN[2]
                    Address         : 0x00000018
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: GAIN
                            Bits            : [7:0]
                            Reset           : 128
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x12
                    Field: OFFSET
                            Bits            : [15:8]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x5a
            Register: CHAN[3]
                    Address         : 0x0000001c
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: GAIN
                            Bits            : [7:0]
                            Reset           : 128
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x13
                    Field: OFFSET
                            Bits            : [15:8]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0x11
    AddrMap: DEBUG
            Register: SCRATCH
                    Address         : 0x00000100
                    Access Width    : 32
                    Register Width  : 32
                    Shared          : False
                    Field: PATTERN
                            Bits            : [31:0]
                            Reset           : 0
                            SW Access       : RW
                            HW Access       : R
                            Current Value   : 0xdeadbeef

If back-door accesses have been enabled the print will contain the current values.
