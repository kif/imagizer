# py3exiv2, vendored and installed as the imagizer.pyexiv2 sub-package

py.extension_module('libexiv2python',
        'exiv2wrapper_python.cpp', 'exiv2wrapper.cpp', 'exiv2wrapper.hpp',
         dependencies : [py_dep, boost_dep, exiv2_dep],
        install: true,
        subdir: 'imagizer/pyexiv2',
        )

py.install_sources([
'pyexiv2/exif.py',
'pyexiv2/__init__.py',
'pyexiv2/iptc.py',
'pyexiv2/metadata.py',
'pyexiv2/preview.py',
'pyexiv2/utils.py',
'pyexiv2/xmp.py'
],
  pure: false,    # Will be installed next to binaries
  subdir: 'imagizer/pyexiv2'  # Folder relative to site-packages to install to
)
