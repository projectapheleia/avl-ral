# Changelog

## [Unreleased]

### Added
- `RegFile`: a register file prints its registers; it printed as `<RegfileNode ...>`. This is how an IP-XACT import presents a nested block.
- Register arrays: a name or path may name an element, `ARR[2]` or `block.ARR[2]`; without an index, `ARR` or `block.ARR`, it matches every element. Each element has its own HDL handle.
- Examples: a register array and a nested address map.

### Changed
- A register read or write without a callback raises `RuntimeError` in place of an assertion.
- `Field.write()` no longer reads a register software cannot read; its other fields are written as 0.
- Names are matched with case on every platform.
- An example runs on Verilator unless `SIM` is set.
- `cocotb` is a declared dependency; `peakrdl`, which was never imported, is not.
- Ruff settings moved to `[tool.ruff.lint]`; `ruff check .` is clean.

### Fixed
- `load_definition()` failed with a `KeyError` on systemrdl-compiler 1.33.
- Register arrays: `find_by_name()` and `find_by_address()` return each element, and printing the RAL no longer raises.
- A second `load_definition()` no longer discards the callbacks of the address maps already loaded.
- An address map instantiated in another is no longer also loaded as a map of its own, so an IP-XACT import no longer finds each register twice.
- Printing: the address has one `0x` prefix, an array element shows its index, the `Value` line that repeated `Reset` is gone, and a field whose HDL value has X or Z no longer raises.
- Examples: `make sim` from `examples/` works, and an example runs without sourcing `avl-ral.sh`.
- Example RTL: a write to `STATUS` took `ERROR_CODE` from the wrong bits.
- Documentation and README: file extension, names, versions and paths corrected.

## [v0.1.0] - 2026-03-02

### Added
- First version
