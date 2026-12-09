"""FIRRTL-dialect (MLIR) front end for fir2pyc.

The dialect text is read into the IR in :mod:`.ir` and then rebuilt into the
same AST that :mod:`fir2pyc.fir_parser` produces, so the lowering pipeline is
shared with the textual .fir front end.
"""
