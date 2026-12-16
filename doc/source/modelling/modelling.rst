Register / Field Modelling
==========================

No effort to model the register or field behavior has been made.

AVL-RAL provides a simple API to allow users to access registers and fields via their programming interface (front-door) and a \
hardware interface (back-door), however no effort is made to predict the results.

The one value AVL-RAL keeps is the shadow: the value it last wrote to or read from a register. It is used only to save \
the read of a write of some of the fields of a register, only where it is turned on, and only for the fields that nothing \
but software changes. See :doc:`/access/access`.
