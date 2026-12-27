# The private libjpeg headers (transupp, jpegint) must match the API version of
# the system libjpeg: 62 on Debian (libjpeg62-turbo), 80 on Ubuntu (libjpeg-turbo8)
jpeg_lib_version = cc.get_define('JPEG_LIB_VERSION',
        prefix: '#include <stdio.h>\n#include <jpeglib.h>',
        dependencies: jpeg_dep)
if jpeg_lib_version not in ['62', '80']
  error('Unsupported JPEG_LIB_VERSION "@0@" (expected 62 or 80)'.format(jpeg_lib_version))
endif
include_jpeg_dirs = 'jpeg/' + jpeg_lib_version

message(include_jpeg_dirs)
py.extension_module('pyexiftran',
        'pyexiftran.pyx', 'exiftran.c', 'filter.c', 'op.c', 'read-bmp.c', 'readers.c', 'read-jpeg.c',
        include_jpeg_dirs+'/transupp.c', 'jpegtools.c', 'genthumbnail.c',
        dependencies : [py_dep, exif_dep, jpeg_dep],
        include_directories : [include_jpeg_dirs],
        # The vendored IJG headers declare functions with JPP((args)), which
        # expands to "()" unless HAVE_PROTOTYPES is set; libjpeg-turbo's jconfig.h
        # no longer sets it, and in C23 (GCC >= 15 default) "()" means "(void)".
        c_args : ['-DHAVE_PROTOTYPES'],
        install: true,
        subdir: 'imagizer',
        )
