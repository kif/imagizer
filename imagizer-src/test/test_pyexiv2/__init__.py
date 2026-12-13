#!/usr/bin/env python
# coding: utf-8
"""Unit tests of py3exiv2, vendored as ``imagizer.pyexiv2``.

Unlike the other imagizer tests, these need the compiled ``libexiv2python``
extension, so they run against a built imagizer (installed, or the
``build/`` tree of ``./bootstrap.py`` put on ``PYTHONPATH``). They are skipped
when ``imagizer.pyexiv2`` cannot be imported, including when importing
imagizer fails on a missing configuration (DefaultRepository).
"""
import unittest

try:
    from imagizer import pyexiv2  # noqa: F401
except Exception as err:
    raise unittest.SkipTest("imagizer.pyexiv2 is not available (%s: %s)"
                            % (type(err).__name__, err))
