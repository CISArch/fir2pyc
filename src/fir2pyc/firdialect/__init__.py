"""FIRRTL-dialect (MLIR) front end for fir2pyc.

The dialect text is read into the IR in :mod:`.ir` and then rebuilt into the
module AST defined in :mod:`fir2pyc.ast`, which the lowering pipeline consumes.
"""
