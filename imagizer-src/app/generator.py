#!/usr/bin/python3
# -*- coding: UTF8 -*-
#******************************************************************************\
# * $Source$
# * $Id$
# *
# * Copyright (C) 2001, Martin Blais <blais@furius.ca>
# * Copyright (C) 2004-2019, Jerome Kieffer <kieffer@terre-adelie.org>
# *
# * This program is free software; you can redistribute it and/or modify
# * it under the terms of the GNU General Public License as published by
# * the Free Software Foundation; either version 2 of the License, or
# * (at your option) any later version.
# *
# * This program is distributed in the hope that it will be useful,
# * but WITHOUT ANY WARRANTY; without even the implied warranty of
# * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# * GNU General Public License for more details.
# *
# * You should have received a copy of the GNU General Public License
# * along with this program; if not, write to the Free Software
# * Foundation, Inc., 675 Mass Ave, Cambridge, MA 02139, USA.
# *
#*****************************************************************************/

"""Generate HTML image gallery pages.

generator is a powerful script that allows one to generate Web page image
galleries with the intent of displaying photographic images on the Web, or for a
CD-ROM presentation and archiving. It generates static Web pages only - no
special configuration or running scripts are required on the server. The script
supports many file formats, hierarchical directories, thumbnail generation and
update, per-image description file with any attributes, and 'tracks' of images
spanning multiple directories. The templates consist of HTML with embedded
Python. Running this script only requires a recent Python interpreter (version 2
or more) and the ImageMagick tools.

All links it generates are relative links, so that the pages can be moved or
copied to different media. Each image page and directory can be associated any
set of attributes which become available from the template (this way you can
implement descriptions, conversion code, camera settings, and more).

You can find the latest version at http://curator.sourceforge.net


Input
------------------------------

The image files need to be organized in a directory structure.

For each image, the following is required:

 - <image>.<ext>: the main image file to be displayed in the html page, where
   <ext> is an image extension (e.g. jpg, gif, etc.)

The following is optional, and will be used if present:

 - <image>.desc: a per-image description file containing user-provided
   attributes about the photograph.  The format is, e.g.:

	  <attribute-name>: <text>
	  <text>
	  <text>

	  <attribute-name>: <text>
	  ...

   Each attribute text is ended with a blank line.  You can inclue all the
   attribute fields you want, it is up to the template file to access them or
   not. There are, however, some special predefined attributes:

	- title: A descriptive title for the image (a short one liner).

	- tracks: <trackname1> <trackname2> ...
	  specifies the tracks that the image is part of

	- ignore: yes
	  specifies that the image should be ignored

 - <image>--<string>.<ext>: alternative representations of the image. Could be
   the original scan plate, or alternative resolutions, or anything else related
   to this image.  The image html page can add links to these alternative
   representations. We assume that we only need to generate an HTML page for the
   main resolution (i.e. smaller resolutions won't have associated web pages)

To configure the generated HTML files, use --save-templates and modify the code
that will appear in the output directory.

The following files can be put in the root:

 - template-image.html: template for image HTML file
 - template-allindex.html: template for global index HTML file
 - template-dirindex.html: template for directory index HTML file
 - template-trackindex.html: template for track index HTML file
 - template-sortindex.html: template for sorted index HTML file

The template is a normal HTML file, the way you like it, except that it contains
certain special tags that get evaluated by the script in a special environment
nwhich contains useful variables and functions.  You can use the following two
tags:

<!--tagcode:
print 'some python code',
for i in images:
	print 'bla'
-->

<!--tag:title-->

The second tag is implemented as 'print <tag contents>,'. You can put
definitions, function calls, whatever you like.  Variable bindings and
definitions will remain between tags.

The templates are looked up in the following order:
 - user-specified path (-templates option)
 - the root of the hierarchy
 - the dir specified in the env var CURATOR_TEMPLATE

If not found, simple fallback templates are used. Remember that under unix,
processing python code with carriage returns will fail the python interpreter
with a Syntax Error.

For a complete description of the environment, look at the code.


Output
------------------------------

Note by default nothing that already exists is overwritten. Use the --no* or
--force* options to disable or force thumbnails, indexes and image pages.
Directories which do not contain images (and whose subdirectories do not contain
images) will be ignored.

For each image:

 - <image>--thumb.<ext>: associated image thumbnail.

 - <image>.html
   (for each image, an associated web page which features it)

Thus you will end up with the following files for each image:

 - <image>.<ext>
 - <image>.desc
 - <image>--<string>.<ext>
 - <image>--<string>.<ext>
 - ...
 - <image>--thumb.<ext>
 - <image>.html

In each subdirectory of the root:

 - dirindex.html: an HTML index of the directory, with thumbnails and
   titles.

In the root:

 - trackindex-<track>.html: for each track, an HTML index of the track, with
   thumbnails and titles.

 - allindex.cidx: a text index of all the pictures, with image filenames and
   titles, each on a single line.

 - allindex.html: an HTML index of all the pictures, with thumbnails and titles,
   and list of tracks.

 - sortindex.html: an HTML index of all the pictures, with some form of sorting
   This output can be used as a global index for sorting images by
   name/date/whatever.  The images in the author's photo gallery are named
   by date so sorting by name is sorting by date, which the default template
   implements.


Usage:
------------------------------
  generator <options> [<root>]

If <root> is not specified, we assume cwd is the root.
"""

# Developer's manual (ahahah):
#
# Rules for filenames:
#
# All filenames are relative to the root. It is up to the template implementor
# to call the rel method to generate relative links. This simplifies
# handling of paths a lot.

__version__ = "$Revision$"
__version_pr__ = '2.0'
__author__ = "Martin Blais <blais@furius.ca>"

#===============================================================================
# EXTERNAL DECLARATIONS
#===============================================================================

import sys
import logging
logging.basicConfig()
logging.root.setLevel(logging.INFO)
logger = logging.getLogger("generator")

from imagizer.encoding import unicode2html

import os
import os.path as op
from functools import lru_cache
from os.path import join, dirname, basename, normpath, splitext
from os.path import isfile, islink, isdir, exists

import re
import string
import time
import random
import locale

import distutils.sysconfig


@lru_cache
def dircache_listdir(d):
     lst = os.listdir(d)
     lst.sort()
     return lst


# here we detect the OS runnng the program so that we can call exftran in the right way
installdir = op.join(distutils.sysconfig.get_python_lib(), "imagizer")
if os.name == 'nt':  # sys.platform == 'win32':
    ConfFile = [op.join(os.getenv("ALLUSERSPROFILE"), "imagizer.conf"), op.join(os.getenv("USERPROFILE"), "imagizer.conf")]
elif os.name == 'posix':
    ConfFile = ["/etc/imagizer.conf", op.join(os.getenv("HOME"), ".imagizer")]
else:
    raise RuntimeError("Your platform does not seem to be an Unix nor a M$ Windows.\nI am sorry but the exiftran binary is necessary to run selector, and exiftran is probably not available for you plateform. If you have exiftran installed, please contact the developper to correct that bug, kieffer at terre-adelie dot org")
    sys.exit(1)

try:
    import Image as PilImage
    import ImageFile
except ImportError:
    try:
        from PIL import Image as PilImage
        from PIL import ImageFile
    except ImportError:
        PilImage = None
ImageFile.MAXBLOCK = 1<<30
PilImage.MAX_IMAGE_PIXELS = None

from imagizer.config    import Config
config = Config()
config.load(ConfFile)
if os.getenv("LANGUAGE"):
    try:
        locale.setlocale(locale.LC_ALL, os.getenv("LANGUAGE"))
    except:
        locale.setlocale(locale.LC_ALL, config.Locale)
else:
    locale.setlocale(locale.LC_ALL, config.Locale)
from imagizer.exif      import Exif
from imagizer.parser    import AttrFile
from imagizer.template import Templates, GALLERY_JS, ZIP_JS, PHOTO_JS
from imagizer.curator import  FCache, urlquote, split_filename, check_thumbnail_size, relative_path as rel
from imagizer.imagemagick import ImageMagick
templates = Templates()
fcachesizes = FCache()
magick = ImageMagick()

hor_sep = "&nbsp;&nbsp;\n"
ver_sep = "<BR>\n"
dirnavsep = " / "
fast_imgexts = [ 'jpeg', 'jpg', 'gif', 'png', 'rgb', 'pbm', 'pgm', 'ppm', \
                 'tiff', 'tif', 'rast', 'xbm', 'bmp' ]
exclude_imgexts = [ 'ico' ]


def imgwhat(filename, fast=None):

    """Faster, sloppier, imgwhat, that doesn't require opening the file if we
    specified that it should be fast."""
    (base, ext) = splitext(filename)
    if ext[1:].lower() in exclude_imgexts:
        return None
    if fast:

        if ext[1:].lower() in fast_imgexts:
            return ext.lower()
        else:
            return None
    else:
        try:
            # Pillow replaces the deprecated (3.11) / removed (3.13) imghdr:
            # Image.open() only reads the header (no pixel decoding). Returns
            # the format string ('JPEG', 'PNG', ...) or None for non-images.
            # UnidentifiedImageError subclasses OSError, as does IOError.
            with PilImage.open(filename) as im:
                return im.format
        except OSError:
            return None


#===============================================================================
# CLASS Directory
#===============================================================================
class Directory(object):
    """Directory class.

    Handles
    """

    def __init__(self, path, parent, root):

        """This constructor is called recursively to implement the recursive find.

        This returns a Directory object.

        :param path: Current directory
        :param parent: path of the root
        :param root: path of the root
        It expects the absolute path to the
        root and a relative directory name.
        """

        self._path = path
        self._basename = basename(path)
        self._parent = parent
        self._subdirs = []
        self._images = []
        self._tracks = []
        self._root = root
        self._attrfile = None
        self._curdir = join(root, path)

        self._pagefn = None  # to be computed outside according to policies

        files = dircache_listdir(join(root, path))

        pattr = join(root, self._path, dirattr_fn)
        longtitle = op.split(self._basename)[1]
        if longtitle not in [config.ScaledImages["Suffix"], config.Thumbnails["Suffix"]]:
            self._attrfile = AttrFile(pattr)
            if exists(pattr) and isfile(pattr):
                self._attrfile.read()
                if list(self._attrfile.keys()):
                    logger.info("  read attributes %s", list(self._attrfile.keys()))
            if "comment" not in self._attrfile:
                self._attrfile["comment"] = ""
            longtitle = op.split(self._basename)[1]
            if "date" not in self._attrfile:
                try:
                    self._attrfile["date"] = time.strftime("%A, %d %B %Y", time.strptime(longtitle[:10], "%Y-%m-%d")).capitalize().decode(config.Coding)
                except:
                    self._attrfile["date"] = ""
            if "title" not in self._attrfile:
                if len(longtitle) > 11 and  len(self._attrfile["date"]) > 1:
                    self._attrfile["title"] = longtitle[11:]
                else:
                    self._attrfile["title"] = longtitle
            if "image" not in self._attrfile:
                self._attrfile["image"] = ""
        ####still a problem with the image names.... it will be resolved 100 lines further down
        imgmap = {}
        for f in files:
            af = join(path, f)
            paf = join(root, af)

            if opts.ignore_links and islink(paf):
                continue

            # add subdir
            if isdir(paf):
                subdir = Directory(af, self, root)
                # ignore directories which do not have images under them.
                if subdir.has_images():
                    self._subdirs.append(subdir)

            # check other files in map
            else:

                # perhaps ignore file
                if opts.ignore_pattern and opts.ignore_re.search(af):
                    logger.info("ignoring file %s", af)
                    continue

                # check for separator
                (dir, base, repn, ext) = split_filename(f, opts.separator)
                # dir should be nothing here.

                # ignore html file
                if not repn and ext == opts.htmlext:
                    continue

                # don't put index bases
                if base in [ 'dirindex', 'allindex', 'sortindex' ]:
                    continue
                if base.startswith('trackindex-'):
                    continue

                try:
                    img = imgmap[ base ]
                except KeyError:
                    img = Image(self, base)
                    imgmap[ base ] = img

                if repn:
                    img._calts.append(repn + ext)
                else:
                    img._salts.append(ext)

        # Detect thumbnails, imagepages, attributes files.
        for i in list(imgmap.keys()):
            e = imgmap[i]
            logger.info("looking for images with base '%s'", os.path.join(e._dir._path, e._base))
            e.cleanAlts()
            if not e.selectName(join(root, path)):
                del imgmap[i]

        for f in imgmap.keys():
            img = imgmap[f]
            img.init(self._attrfile)
            if img._ignore:
                if opts.quiet:
                    logger.info("ignoring %s from desc file ignore tag.", img._base)
                continue
            self._images.append(img)

        if longtitle not in [config.ScaledImages["Suffix"], config.Thumbnails["Suffix"]]:
        # fix the problem if there are many pages ...
            if self._attrfile["image"] != "":
                if not op.isfile(join(self._curdir, self._attrfile["image"])):
                    found = False
                    source = op.splitext(self._attrfile["image"])[0]
#                    sys.stderr.write("source= %s\n"%source)
                    for i in self._subdirs:
#                        sys.stderr.write("possibilite= %s\n"%[j._base for j in i._images])
                        if source in [j._base for j in i._images]:
                            self._attrfile["image"] = op.join(op.split(i._path)[1], self._attrfile["image"])
                            found = True
                            break
                    if not found: self._attrfile["image"] = ""
        # here we try to find an random image that will represente the whole folder
            if self._attrfile["image"] == "":
                if len(self._images) > 0:
                    self._attrfile["image"] = self._images[random.randrange(len(self._images))]._base
#                    sys.stderr.write("image au hasard = %s \n"%self._attrfile["image"])
                else:
#                    sys.stderr.write("pas d'images, uniquement les chox suivants : %s\n"%[i._path for i in self._subdirs])
                    for i in self._subdirs:
                        if len(i._attrfile["image"]) > 0:
                            self._attrfile["image"] = op.join(op.split(i._path)[1], i._attrfile["image"])
                            break
        if self._attrfile:
            if len(self._attrfile["title"]) > 0 and len(self._attrfile["date"]) > 0:
                self._attrfile.write()

        self._images.sort(key=lambda a:a._base)

        # compute directory files' trackmap (incomplete tracks, just to get
        # the list of keys)
        mmap = computeTrackmap(self._images)
        self._tracks = list(mmap.keys()).sort()

    def visit(self, functor, *args):
        """Visitor pattern
        :param functor: function to be applied to all sub-directories
        """
        for sd in self._subdirs:
            sd.visit(functor, *args)
        functor(self, *args)

    def get_all_images(self):
        """Gathers and returns all images in this directory and in its
        subdirectories."""
        images = list(self._images)
        for s in self._subdirs:
            images += s.get_all_images()
        return images

    def get_all_dirs(self):
        """Gathers and returns all dirnames and subdirnames from this
        directory."""
        dirs = [ self ]
        for d in self._subdirs:
            if d.has_images():
                dirs += d.get_all_dirs()
        return dirs

    def has_images(self):
        """Returns true if this directory has images, or if any of it
        subdirectories has images."""
        if len(self._images) > 0:
            return True
        for s in self._subdirs:
            if s.has_images():
                return True
        return False

#-------------------------------------------------------------------------------
#
def Dir_cmpdates(dir1, dir2):
    """Compare two subdirectories by date."""

#     t1, t2 = map(lambda x: os.stat(x._path).st_ctime, [dir1, dir2])
    t1, t2 = [os.stat(x._path).st_ctime for x in [dir1, dir2]]
    c = cmp(t1, t2)
    if c != 0:
        return c
    return cmp(dir1, dir2)


#===============================================================================
# CLASS Image
#===============================================================================

class Image(object):
    """Image specific processing and storage.

    """

    def __init__(self, dir, base):
        """Constructor. Initialize to accumulation information.
        :param dir:
        :param base:
        """

        self._dir = dir  # directory object
        self._base = base  # base (e.g. dscn0111)
        self._repn = None  # suffix, if present (e.g. --800x800)
        self._ext = None  # file extension (e.g. .jpg)

        self._salts = []  # simple alt.repns. (i.e. base.ext)
        self._calts = []  # complex alt.repns (i.e. base--repn.ext)
        self._size = None
        self._thumbfn = None  # thumbnail filename (i.e. base--thumb.gif)
        self._thumbsize = None
        self._scaledfn = None
        self._scaledsize = None
        self._attr = None  # attributes filename boolean
        self._title = ''  # to be computed upon init()

        self._pagefn = None  # to be computed outside according to policies
        self._comment = None  # Description in Jpeg comment
        self._exif = None  # Exif tags

    #---------------------------------------------------------------------------
    #
    def init(self, dirattrfile=None):
        """Performs proper initialization.
        :param dirattrfile: path of the attr-file associated
        """

        self._filename = join(self._dir._path, self._base)
        if self._repn: self._filename += opts.separator + self._repn
        if self._ext: self._filename += self._ext

        # Create attrfile object.
        if self._attr:
            pattr = join(opts.root, self._dir._path, \
                             self._base + self._attr)
            if exists(pattr) and isfile(pattr):
                attr = AttrFile(pattr)
                attr.read()
                if list(attr.keys()):
                    logger.info("  read attributes %s", list(attr.keys()))

                self._attr = attr

        # Special pre-defined attributes.
        # FIXME these up in ctor?
        self._tracks = []
        self._ignore = 0

        self._dirattr = dirattrfile

        for a in [ self._dirattr, self._attr ]:
            if a:
                try:
                    self.handleDescription(a)
                except Exception:
                    msg = f"in attributes file {a._path}"
                    logger.error(msg)
                    sys.stderr.write("Error: "+msg)

        filename = join(opts.root, self._filename)
        try:
            self._exif, self._comment = exif(filename)
        except Exception as err:
            logger.error(f"Could not parse Exif in file `{filename}`")
            raise err
        # no title, so use something unique to the image, it's path
        if not self._title:
            self._title = join(self._dir._path, self._base)

        # make up map of altrepns
        self._altrepns = {}
        for k in self._salts:
            self._altrepns[ k[1:] ] = self._base + k
        for k in self._calts:
            self._altrepns[ k ] = self._base + opts.separator + k

    def __repr__(self):
        t = "Image( %s, %s, %s, %s,\n" % \
            (self._dir, self._base, self._repn, self._ext)
        t += "       %s, %s, %s,\n" % \
             (self._salts, self._calts, self._thumbfn)
        t += "       %s )\n" % self._attr
        return t

    def cleanAlts(self):
        """Clean up found alt.repns, thumbnails, attributes files, etc."""

        # Detect html files, remove them in the altrepn
        try:
            idx = self._salts.index(opts.htmlext)
            logger.info("  detected existing imagepage '%s'" , opts.htmlext)
            del self._salts[idx]
        except ValueError:
            pass

        # Detect attributes files, remove them in the altrepn
        try:
            idx = self._salts.index(opts.attrext)
            logger.info("  detected attributes file '%s'", opts.attrext)
            self._attr = self._salts[idx]
            del self._salts[idx]
        except ValueError:
            pass

        # Detect thumb file, separate them from altrepns
        for k in self._calts:
            if k.startswith(opts.thumb_sfx):
                logger.info("  detected thumb file '%s'", k)
                self._thumbfn = k
                self._calts.remove(k)
                break

    def selectName(self, absdirname):
        """Select base file (image file) for image page generation. Returns true
        if it could find a suitable one."""

        logger.info("  %s%s", self._salts , self._calts)

        #
        # choose one representation for the imagepage
        #

        # 1) the first of the affinity repn which is an image file
        for ref in opts.repn_affinity:
            for f in self._salts + self._calts:
                if ref.search(f):
                    ff = self._base + opts.separator + f
                    paf = join(absdirname, ff)
                    if imgwhat(paf, opts.fast):
                        if f in self._salts:
                            self._salts.remove(f)
                            self._ext = f
                        else:
                            self._calts.remove(f)
                            (self._repn, self._ext) = splitext(f)

                        logger.info("  choosing affinity '%s'", f)
                        return 1
                    else:
                        logger.info("  ignoring non-image '%s'", f)

        # 2) the first of the base files which is an image file
        if opts.use_repn:
            # 3) with the first of the alternate representations which
            #    is an image file.
            eee = self._salts + self._calts
        else:
            eee = self._salts

        for f in eee:
            if not f.startswith('.'):
                f = opts.separator + f
            ff = self._base + f
            paf = join(absdirname, ff)
            if imgwhat(paf, opts.fast):
                if f in self._salts:
                    self._salts.remove(f)
                    self._ext = f
                else:
                    self._calts.remove(f)
                    (self._repn, self._ext) = splitext(f)
#                logger.info( "  choosing imagefile '%s'" % f
                return 1
            else:
                logger.info("  ignoring non-image '%s'", f)

#        logger.info( "  no imagepage for base '%s'" % self._base
        return 0

    def handleDescription(self, attrfile):
        """Two description files, with precedence for the first."""

        tracks = attrfile.get('tracks')
        if tracks:
            intracks = string.split(tracks)
            self._tracks = []
            for i in intracks:
                if i not in self._tracks:
                    self._tracks.append(i)

        ignore = attrfile.get('ignore')
        if ignore:
            self._ignore = 1

        title = attrfile.get('title')
        if title:
            self._title = title

    def generate_thumbnail(self):
        """Generates a thumbnail for an image.

        Make it so that the longest dimension is the specified dimension."""

        if not self._thumbfn:
            return

        aimgfn = join(opts.root, self._filename)
        if not opts.fast:
            self._size = imageSize(aimgfn)

        athumbfn = join(opts.root, self._thumbfn)

        if opts.thumb_force:
            logger.info("forced regeneration of '%s'", self._thumbfn)
        elif not exists(athumbfn):
            logger.info("thumbnail absent '%s'", self._thumbfn)
        else:
            # Check if thumbsize has changed
            if not opts.fast:
                self._thumbsize = imageSize(athumbfn)
                if not check_thumbnail_size(self._size, self._thumbsize, opts.thumb_size):
                    logger.info("thumbnail '%s size has changed", self._thumbfn)
                    try:
                        # Clear cache for thumbnail size.
                        del imageSizeCache[ athumbfn ]
                    except Exception:
                        pass
                else:
                    logger.debug("thumbnail '%s' already generated (size ok)", self._thumbfn)
                    return
            else:
                logger.info("thumbnail '%s' already generated", self._thumbfn)
                return

        if opts.no_magick:
            logger.info("ImageMagick tools disabled, can't create thumbnail")
            return

        # create necessary directories
        d = dirname(athumbfn)
        if not os.path.exists(d):
            os.makedirs(d)

        if opts.pil and PilImage:
            try:
                im = PilImage.open(aimgfn)
                im.thumbnail((opts.thumb_size, opts.thumb_size), config.Thumbnails["Interpolation"])
                im.save(athumbfn)
                self._thumbsize = im.size
            except IOError as e:
                raise SystemExit("Error: identifying file '%s': %s" % (aimgfn, e))
        else:
            cmd = ['convert',
                   "-border", "2x2",
                   '-geometry", "%dx%d' % (opts.thumb_size, opts.thumb_size)]

            if opts.thumb_quality:
                cmd += ['-quality', '%d' % opts.thumb_quality]

            # This doesn't add text into the picture itself, just the comment in
            # the header.
            if opts.copyright:
                cmd += ['-comment', opts.copyright]

            # We use [1] to extract the thumbnail when there is one.
            # It is harmless otherwise.
            subimg = ""
            if self._ext.lower() in [ ".jpg", ".tif", ".tiff" ]:
                subimg = "[1]"

            cmd += [aimgfn + subimg, athumbfn]

            logger.info("generating thumbnail '%s'", self._thumbfn)
            out, err = magick.run(*cmd)
            if err:
                logger.error("Running convert program on %s:\n%s", aimgfn, err)

                if subimg and re.compile('Unable to read subimage').search(err):
                    logger.info("retrying without subimage")
                    cmd = cmd[:-2] + [aimgfn, athumbfn]
                    out, err = magick.run(*cmd)
                    if err:
                        logger.error("Running convert program on %s:\n%s" % aimgfn, err)
            else:
                self._thumbsize = imageSize(athumbfn)

    def generate_scaled(self):

        """Generates a scaled image for screen size.

        Make it so that the longest dimension is the specified dimension."""

        if not self._scaledfn:
            return

        aimgfn = join(opts.root, self._filename)
        if not opts.fast:
            self._size = imageSize(aimgfn)

        ascaledfn = join(opts.root, self._scaledfn)

        if opts.scaled_force:
            logger.info("forced regeneration of '%s'", self._scaledfn)
        elif not exists(ascaledfn):
            logger.info("thumbnail absent '%s'", self._scaledfn)
        else:
            # Check if scaledsize has changed
            if not opts.fast:
                self._scaledsize = imageSize(ascaledfn)
                if not check_thumbnail_size(self._size, self._scaledsize, opts.scaled_size):
                    logger.info("thumbnail '%s size has changed", self._scaledfn)
                    try:
                        # Clear cache for thumbnail size.
                        del imageSizeCache[ ascaledfn ]
                    except Exception:
                        pass
                else:
                    logger.info("thumbnail '%s' already generated (size ok)", self._scaledfn)
                    return
            else:
                logger.info("thumbnail '%s' already generated", self._scaledfn)
                return

        if opts.no_magick:
            logger.warning("ImageMagick tools disabled, can't create thumbnail")
            return

        # create necessary directories
        d = dirname(ascaledfn)
        if not exists(d):
            os.makedirs(d)

        if opts.pil and PilImage:
            try:
                im = PilImage.open(aimgfn)
                im.thumbnail((opts.scaled_size, opts.scaled_size), config.ScaledImages["Interpolation"])
                im.save(ascaledfn)
                self._scaledsize = im.size
            except IOError as e:
                raise SystemExit("Error: identifying file '%s': %s" % (aimgfn, e))

        else:

            cmd = ['convert',
                   "-border", "2x2",
                   '-geometry', '%dx%d' % (opts.scaled_size, opts.scaled_size)]

            if opts.scaled_quality:
                cmd += ['-quality', '%d' % opts.scaled_quality]

            # This doesn't add text into the picture itself, just the comment in
            # the header.
            if opts.copyright:
                cmd += ['-comment', opts.copyright]

            # We use [1] to extract the thumbnail when there is one.
            # It is harmless otherwise.
            subimg = ""
            if self._ext.lower() in [ ".jpg", ".tif", ".tiff" ]:
                subimg = "[1]"

            cmd += [aimgfn + subimg, ascaledfn]

            logger.info("generating scaled '%s'", self._scaledfn)
            out, err = magick.run(*cmd)
            if err:
                logger.error("Running convert program on %s:\n%s", aimgfn, err)

                if subimg and re.compile('Unable to read subimage').search(err):
                    logger.info("retrying without subimage")
                    cmd = cmd[:-2] + [aimgfn, ascaledfn]
                    out, err = magick.run(*cmd)
                    if err:
                        logger.error("Running convert program on %s:\n%s" % aimgfn, err)
            else:
                self._scaledsize = imageSize(ascaledfn)


#===============================================================================
# IMAGE SIZE CACHE
#===============================================================================

def imageSizeNoCache(filename):
    """Non-caching finding out the size of an image file.
    :param filename: name of the image file
    :return: 2-tuple (width, height)
    """

    if opts.no_magick:
        return (0, 0)

    if opts.pil:

        try:
            im = PilImage.open(filename)
            s = im.size
        except IOError as e:
            raise SystemExit("Error: identifying file '%s': %s" % (filename, e))

        return s

    elif not opts.old_magick:

        cmd = ['identify', '-format', '"%w %h"' + filename]
        output, err = magick.run(cmd)
        try:
            width, height = [int(i) for i in output.split()]
        except ValueError:
            logger.error("parsing identify output on %s: %s" % filename, output)
            return (0, 0)
        if err:
            logger.error("running identify program on %s: %s" % filename, err)
            return (0, 0)
        return (width, height)

    else:
        # Old imagemagick doesn't have format tags
        cmd = ['identify', filename]
        output, err = magick.run(cmd)
        if err:
            logger.error("running identify program on %s: %s" % filename, err)
            return (0, 0)

        out = output.split()
        mre = re.compile("([0-9]+)x([0-9]+)")
        mo = mre.match(out[1])
        if not mo:
            mo = mre.match(out[2])
        if mo:
            (width, height) = [int(i) for i in mo.groups()]
            return (width, height)
        logger.warning("could not identify size for image '%s" % filename)
        return (0, 0)


#-------------------------------------------------------------------------------
#


szre = re.compile(r'(\d+)x(\d+)')

imageSizeCache = {}

def imageSize(path):

    """Returns the ( width, height ) image size pair.  Filename must be
    absolute. This method uses a cache to avoid having to reopen an image file
    multiple times."""



    sizestr = fcachesizes.lookup(path)
    if sizestr is not None:
        mo = szre.match(sizestr)
        if mo:
            return (int(mo.group(1)), int(mo.group(2)))
    # else: go on...

    try:
        size = imageSizeCache[path]
        fcachesizes.store(path, "%dx%d" % size)
        return size
    except KeyError:
        size = imageSizeNoCache(path)
        imageSizeCache[path] = size
        fcachesizes.store(path, "%dx%d" % size)
        return size

    # We assume that the images don't change for the
    # duration that we build this cache.


#===============================================================================
# PAGE GENERATION
#===============================================================================

#-------------------------------------------------------------------------------
#
def generatePage(fn, ttype, environ):

    """Generates an index page, replacing the tags as needed."""

    # create necessary directories
    d = dirname(join(opts.root, fn))
    if not exists(d):
        os.makedirs(d)

    environ['cd'] = dirname(fn)

    # Write out modified file.
    try:
        afn = join(opts.root, fn)
        with open(afn, "w") as tfile:
            templates.execute(tfile, ttype, environ)

    except IOError as e:
        logger.error("%s cannot open file: %s", e, fn)

#-------------------------------------------------------------------------------
#
def generateSummary(fn, allimages):

    """Generates the text index that could be used by other processing tools."""

    # create necessary directories
    d = dirname(join(opts.root, fn))
    if not exists(d):
        os.makedirs(d)

    otext = u""

    for i in allimages:
        line = i._filename
        line += ','
        if i._title:
            line += i._title
        otext += line.replace('\n', ' ') + '\n'

    # Write out file.
    try:
        afn = join(opts.root, fn)
        tfile = open(afn, "wb")
        tfile.write(otext.encode(config.Coding))
        tfile.close()

    except IOError as  error:
        logger.error("can't open file: %s; %s", fn, error)


def computeTrackmap(imagelist):
    """Computes a map of files in each track. The key is the track name."""
    tracks = {}
    for i in imagelist:
        for t in i._tracks:
            if t not in tracks:
                tracks[t] = [i]
            else:
                tracks[t].append(i)
    return tracks


def clean(allimages, alldirs):
    """Removes the files generated by generator in the current directory and
    below."""

    for img in allimages:
        # Delete HTML files
        htmlfn = join(opts.root, img._dir._path, img._pagefn)
        if exists(htmlfn):
            logger.info("Deleting %s", htmlfn)
            try:
                os.unlink(htmlfn)
            except Exception as error:
                logger.error("Error: deleting %s (%s: %s)", htmlfn, type(error), error)

        # Delete thumbnails
        if img._thumbfn:
            thumbfn = join(opts.root, img._thumbfn)
            if exists(thumbfn):
                logger.info("Deleting %s", thumbfn)
                try:
                    os.unlink(thumbfn)
                    img._thumbfn = None
                except Exception as error:
                    logger.error("Error: deleting %s (%s: %s)", thumbfn, type(error), error)

    for d in alldirs:
        files = dircache_listdir(join(opts.root, d._path))

        # Delete HTML files in directories
        for f in files:
            fn = join(opts.root, d._path, f)
            if f in [ dirindex_fn, allindex_fn, allcidx_fn,
                      sortindex_fn, css_fn ] or \
               f.startswith('trackindex-'):
                logger.info("Deleting %s", fn)
                try:
                    os.unlink(fn)
                except Exception as error:
                    logger.error("Error: deleting %s (%s: %s)", fn, type(error), error)

            if f == index_fn and islink(fn):
                os.unlink(fn)

################################################################################
# Few functions used by the template generator
################################################################################

def imageSrc(cd, image, xtra=''):

    assert(image._filename)
    if image._size:
        (w, h) = image._size
        iss = '<img src="%s" width="%d" height="%d" alt="%s" %s />' % \
              (urlquote(rel(image._filename, cd)), w, h, image._base, xtra)
    else:
        iss = '<img src="%s" alt="%s" %s />' % \
              (urlquote(rel(image._filename, cd)), image._base, xtra)

    return iss

#---------------------------------------------------------------------------
#
def thumbImage(cd, image, xtra=''):

    assert(image._thumbfn)
    if image._thumbsize:
        (w, h) = image._thumbsize
        iss = '<img CLASS="thumb" src="%s" width="%d" height="%d" alt="%s" %s>' % \
              (urlquote(rel(image._thumbfn, cd)), w, h, image._base, xtra)
    else:
        iss = '<img CLASS="thumb" src="%s" alt="%s" %s>' % \
              (urlquote(rel(image._thumbfn, cd)), image._base, xtra)

    return '<a href="%s">\n%s</a>' % (urlquote(rel(image._pagefn, cd)), iss)

#---------------------------------------------------------------------------
#
def scaledImage(cd, image, xtra=''):

    assert(image._scaledfn)
    if image._scaledsize:
        (w, h) = image._scaledsize
        iss = '<img CLASS="thumb" src="%s" width="%d" height="%d" alt="%s" %s>' % \
              (urlquote(rel(image._scaledfn, cd)), w, h, image._base, xtra)
    else:
        iss = '<img CLASS="thumb" src="%s" alt="%s" %s>' % \
              (urlquote(rel(image._scaledfn, cd)), image._base, xtra)

    return '<a href="%s">\n%s</a>' % (urlquote(rel(image._filename, cd)), iss)


#---------------------------------------------------------------------------
#
def table(dstdir, images, textfun=None, cols=4):

    """(images: seq of Image, textfun: function, cols: int)

    Utility function that generates a table with thumbnails for the given
    images. Specify textfun a callback if you want to include some text
    under each image. cols is the number of columns.  Of course, you're free
    to define your own table making function within the template itself if
    you don't like this one."""

    if len(images) == 0:
        return ""

    lstxt = []
    idx = 0
    lstxt.append('<center><table width="100%">')
    while idx < len(images):

        if len(images) - idx >= cols:
            isubset = images[idx:idx + cols]
            idx += cols
        else:
            isubset = images[idx:]
            idx += len(isubset)

        # Separate tables provide for tighter fitting of thumbnails.
#        lstxt.append( '<center><table width="100%">'
        lstxt.append('<tr align=center>')
        for i in isubset:
            lstxt.append('<td>')
            # altname = 'alt="%s"' % i._title

            lstxt.append(thumbImage(dstdir, i))
            if textfun:
                lstxt.append(textfun(i))

            lstxt.append("</td>")

        for i in range(cols - len(isubset)):
            lstxt.append("<td></td>")

        lstxt.append("</tr>")

    lstxt.append("</table></center>")

    return os.linesep.join(lstxt)

def twoColumns(dstdir, images):
    lstxt = []
    lstxt.append('<table cols=2 width=\"100%\"><tr><td>')
    lstxt.append('<ul><font size=-2>')
    for i in images[:len(images) // 2 ]:
        lstxt.append('<li><a href=\"%s\">%s</a></li>' % (rel(i._pagefn, dstdir), i._title))
    lstxt.append('</font></ul>')

    lstxt.append('</td><td>')
    lstxt.append('<ul><font size=-2>')
    for i in images[ len(images) // 2: ]:
        lstxt.append('<li><a href=\"%s\">%s</a></li>' % (rel(i._pagefn, dstdir), i._title))
    lstxt.append('</font></ul>')
    lstxt.append('</td></tr></table>')

    return os.linesep.join(lstxt)


def imagePile(dstdir, images):
    if not images:
        return ""

    lstxt = []
    lstxt.append('<center>')
    for i in images:
        lstxt.append(thumbImage(dstdir, i))
    lstxt.append("</center>")

    return os.linesep.join(lstxt)


def dirnav(cd, directory, rootname="(root)", dirsep=dirnavsep):
    """
    Utility that generates an anchored HTML representation for a
    directory within the image hierarchy. You can click on the directory
    names.
    (rootname: string, dirsep: string, dir: Directory, ignoreCurrent: bool)

    :param cd: ??
    :param directory: Directory instance
    :param rootname: name exposed in HTML page for the top level (root)
    :param dirsep: separator between directories in the web page
    """
    d = directory
    dirs = []
    while d:
        dirs.insert(0, d)
        d = d._parent

    comps = []
    for d in dirs:
        f = urlquote(os.path.join(rel(d._pagefn, cd)))
        if d._parent is None:
            name = rootname
        elif d._attrfile and d._attrfile.get("title"):
            name = unicode2html(d._attrfile.get("title"))
        else:
            name = d._basename

        comps.append('<a href="%s">%s</a>' % (f, name))

    return ('\n%s\n' % dirsep).join(comps)

def next(image, imglist):
    idx = imglist.index(image)
    if idx + 1 < len(imglist):
        return imglist[idx + 1]
    return None

def prev(image, imglist):
    idx = imglist.index(image)
    if idx - 1 >= 0:
        return imglist[idx - 1]
    return None

def cycnext(image, imglist):
    idxnext = (imglist.index(image) + 1) % len(imglist)
    return imglist[idxnext]

def cycprev(image, imglist):
    idxprev = (imglist.index(image) - 1) % len(imglist)
    return imglist[idxprev]

def textnav(dstdir, image, imglist, midtext="", middest=None, pcycling=0):
    """(imglist: seq of Image, midtext: string, middest: string,
    pcycling: bool)

    Returns an HTML snippet for a text track navigation widget. Set
    pcycling to 1 if you want it cycling."""

    if pcycling == 1:
        prevfunc = cycprev
        nextfunc = cycnext
    else:
        prevfunc = prev
        nextfunc = next

    lstxt = []

    pi = prevfunc(image, imglist)
    if pi:
        lstxt.append("<a href=\"%s\">" % rel(pi._pagefn, dstdir))
        lstxt.append("<font size=\"-2\">prev</font></a>")

    if midtext:
        lstxt.append("[")
        if middest:
            lstxt.append("<a href=\"%s\"><font size=\"-2\">%s</font></a>" % (urlquote(middest), midtext))
        else:
            lstxt.append("<font size=\"-2\"> %s </font>" % midtext)
        lstxt.append("]")
    else:
        if pi:
            lstxt.append("&nbsp;")

    ni = nextfunc(image, imglist)
    if ni:
        lstxt.append("<a href=\"%s\">" % rel(ni._pagefn, dstdir))
        lstxt.append("<font size=\"-2\">next</font></a>")

    return os.linesep.join(lstxt)


def desc_index(directory):
    """Retrive the attribute from a directory


    :param directory: Directory object
    :return: Attr object
    """
    if directory._attrfile:
        return directory._attrfile
    file_ind = join(dir._path, config.CommentFile)
    attr = None
    if op.exists(file_ind):
        attr = AttrFile(file_ind)
        attr.read()
    return attr


def sous_titre(image):
    "Provide a subtitle for an image"
    s_titre = '<br> \n <font SIZE="-2">%s</font>' % image._base
    description = None
    if image._attr:
        description = image._attr.get('description')
    elif image._comment:
        description = unicode2html(image._comment.replace("<BR>", "\n")).replace("\n", "<BR>")
    if description:
        s_titre += '<br>\n' + description
    return s_titre


def exif(filename):
    """return exif data + title from the photo"""
    clef = [ 'Exif.Image.Make',
             'Exif.Image.Model',
             'Exif.Image.DateTime',
             'Exif.Photo.ExposureTime',
             'Exif.Photo.FNumber',
             'Exif.Photo.DateTimeOriginal',
             'Exif.Photo.DateTimeDigitized',
             'Exif.Photo.ShutterSpeedValue',
             'Exif.Photo.ApertureValue',
             'Exif.Photo.ExposureBiasValue',
             'Exif.Photo.Flash',
             'Exif.Photo.FocalLength',
             'Exif.Photo.ISOSpeedRatings'
            ]
    data = {}
    image_exif = Exif(filename)
    try:
        comment = image_exif.comment
    except Exception as err:
        logger.warning("%s: Unable to read comment from %s", type(err).__name__, filename)
        comment = ""

    for i in clef:
        try:
            data[i] = str(image_exif.interpretedExifValue(i)).capitalize()
        except Exception as err:
            data[i] = ""
            logger.warning("%s: Unable to read key %s from %s", type(err).__name__, i, filename)
    return data, comment

################################################################################
# Visitor pattern helper functions
################################################################################

def walk_for_images(directory, environ):
    for d in directory._subdirs:
        walk_for_images(d, environ)
    for img in directory._images:
        environ['dir'] = directory
        environ['image'] = img
        logger.info("generating image page %s", img._pagefn)
        generatePage(img._pagefn, 'image', environ)


def walk_for_index(directory, environ):
    # this does not do make the link for existing dirindex
    if directory.has_images():
        environ['dir'] = directory
        logger.info("generating dirindex %s", directory._pagefn)
        generatePage(directory._pagefn, 'dirindex', environ)

        lnfn = join(opts.root, directory._path, index_fn)
        if os.path.islink(lnfn):
            os.remove(lnfn)
        if not (opts.no_links or opts.out_onedir) and \
               not os.path.exists(lnfn) and not os.path.islink(lnfn):
            # css_fn is relative to opts.root; make it relative to this
            # redirect page (root -> "html/style.css", a day dir -> "../html/style.css").
            css_rel = os.path.relpath(css_fn, directory._path or ".")
            dirindex_rel = os.path.relpath(directory._pagefn, directory._path or ".")
            with open(lnfn, "w") as f:
                f.write('''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="''' + css_rel + '''">
<title>Redirection</title>
<meta http-equiv="refresh" content="0;URL=''' + dirindex_rel + '#''')
                f.write(config.WebPageAnchor)
                f.write('''">
</head>
<body>
<p>Redirection vers <a href="''' + dirindex_rel + '#')
                f.write(config.WebPageAnchor)
                f.write('''">la galerie</a>&hellip;</p>
</body>
</html>''')


def prepend(path, pfx):
    (d, f) = os.path.split(path)
    return os.path.join(d, pfx, f)

def prepend_dir_visitor(directory, root):
    directory._pagefn = os.path.join(root, directory._pagefn)

#===============================================================================
# MAIN
#===============================================================================

def main():
    logging.basicConfig()

    import optparse
    parser = optparse.OptionParser(__doc__.strip(), version=__version_pr__)
    parser.add_option('--help-script', action='store_true',
                      help="show scripting environment documentation.")
    parser.add_option('-v', '--verbose', action='store_true', dest="verbose",
                      help="run verbosely (default)")
    parser.add_option('-q', '--quiet', action='store_false', dest="quiet",
                      default=True, help="run quietly (turns verbosity off)")
    parser.add_option('--no-links', action='store_true',
                      help="don't make links to HTML directory indexes")

    parser.add_option('--use-repn', action='store', help="""Don't
                      generate an image page if there is no base file (i.e. a
                      file without an alternate repn suffix. The default
                      selection algorithm is to choose 1) the first of the
                      affinity repn which is an image file (see repn-affinity
                      option), 2) the first of the base files which is an image
                      file, 3) (optional) the first of the alternate
                      representations which is an image file.  This option adds
                      step (3).""")

    parser.add_option('--repn-affinity', action='store', help=r"""Specifies
                      a comma separated list of regular expressions to match for
                      alt.repn files and file extensions to prefer when
                      searching for a main image file to generate a page for
                      (e.g. \"\.jpg,--768\..*,\.gif\".""")

    parser.add_option('-t', '--templates', action='store', help="""specifies the
                      directory where to take templates from (default:
                      root). This takes precedence over the CURATOR_TEMPLATE
                      environment variable AND over the root""")

    parser.add_option('--rc', action='store', help="""specifies an
                      additional global file to include and run in the page
                      environment before expanding the templates.  This can be
                      used to perform global initialization and customization of
                      template variables.  The file template-rc.py is searched
                      in the same order as for templates and is executed in that
                      order as well.  Note that output when executing this goes
                      to stdout.""")

    parser.add_option('--rccode', action='store', help="""specifies
                      additional global init code to run in the global
                      environment.  This can be used to parameterize the
                      templates from the command line (see option --rc).""")


    parser.add_option('--save-templates', action='store', help="""saves
                      the template files in the root of the hierarchy.  Previous
                      copies, if existing and different from the current
                      template, are moved into backup files.  This can be useful
                      for keeping template files around for future regeneration,
                      or for saving a copy before editing.""")

    parser.add_option('-k', '--ignore-errors', action='store_true',
                      help="ignore errors in templates")

    parser.add_option('-I', '--ignore-pattern', action='store',
                      help="regexp to specify image files to ignore")

    parser.add_option('--htmlext', action='store', default=".html",
                      help="specifies html files extension (default: '.html')")

    parser.add_option('--attrext', action='store', default='.desc',
                      help="""specifies attributes files extension (default: '.desc')""")

    parser.add_option('--thumb-sfx', action='store', default='thumb.jpg',
                      help="""specifies the thumbnail alt.repn. suffix (default: 'thumb.jpg')""")

    parser.add_option('--scaled-sfx', action='store', help="""specifies the
                      thumbnail alt.repn. suffix (default: 'scaled.jpg')""")

    parser.add_option('-p', '--separator', action='store', default="--",
                      help="""specify the image basename separator from the suffix and extension (default: --)""")

    parser.add_option('-C', '--copyright', action='store',
                      help="""specifies a copyright notice to include in image conversions""")

    group = optparse.OptionGroup(\
        parser, "Conversion tools",
        "Selects options related to conversion tools.")

    group.add_option('--magick-path', action='store', metavar="PATH",
                     help="specify imagemagick path to use")

    group.add_option('--old-magick', action='store_true',
                     help="use old imagemagick features")

    group.add_option('--new-magick', action='store_false',
                     dest="old_magick", help="use new imagemagick features")

    group.add_option('--no-magick', action='store_true',
                     help="disable using imagemagick (disable conversions)")
    # FIXME remove this option at some point

    group.add_option('--pil', action='store_true', help="""use the Python
                      Imaging Library (PIL) instead of the Imagemagick
                      tools (default).""")
    parser.add_option_group(group)

    parser.add_option('-s', '--thumb-size', action='store',
                      help="specifies size in pixels of thumbnail largest side")

    parser.add_option('-F', '--thumb-force', action='store_true',
                      help="regenerate and xoverwrite existing thumbnails")

    parser.add_option('-Q', '--thumb-quality', action='store', help="""specify
                      quality for thumbnail conversion (see convert(1))""")

    parser.add_option('--scaled-size', action='store',
                      help="specifies size in pixels of scaled image largest side")

    parser.add_option('--scaled-force', action='store_true',
                      help="regenerate and xoverwrite existing scaled image")

    parser.add_option('--scaled-quality', action='store', help="""specify
                      quality for scaled image conversion (see convert(1))""")

    parser.add_option('-X', '--fast', action='store_true', help="""disables some
                      miscalleneous slow checks, even if the consistency can be
                      shaken up. Don't use this, this is a debugging tool""")

    parser.add_option('-l', '--ignore-links', action='store_true',
                      help="Ignore symbolic links to image files.")

    parser.add_option('--clean', action='store_true', help="""remove all
                      files generated by generator.  generator exits after clean
                      up.""")

    group = optparse.OptionGroup(\
        parser, "Output method",
        "Selects where the output files will be located .")

    group.add_option('-D', '--out-along', action='store_true',
                     help="Put outputs along with files.")

    group.add_option('-S', '--out-subdirs', action='store_true',
                     help="Put outputs in subdirectories of the directories (default).")

    group.add_option('-O', '--out-onedir', action='store_true',
                     help="Put all outputs in a single output subdirectory.")
    parser.add_option_group(group)

    global opts
    opts, args = parser.parse_args()

    if len(args) == 0:
        if isdir(config.WebRepository):
            opts.root = config.WebRepository
        else:
            opts.root = os.getcwd()
    elif len(args) == 1:
        opts.root = args[0]
    elif len(args) > 1:
        logger.error("Error: can only specify one root.")
        sys.exit(1)

    #
    # end options parsing.
    #


    # Initialize the global cache
    fcachesizes.load(join(opts.root, '.fcache'))

    #
    # set defaults
    #

    if not opts.thumb_size:
        opts.thumb_size = config.Thumbnails["Size"]

    if not opts.scaled_size:
        opts.scaled_size = config.ScaledImages["Size"]


    if not opts.thumb_sfx:
        opts.thumb_sfx = config.Thumbnails["Suffix"] + config.Extensions[0]  # "thumb.jpg" will create jpg thumbnails by default

    if not opts.scaled_sfx:
        opts.scaled_sfx = config.ScaledImages["Suffix"] + config.Extensions[0]  # "scaled.jpg"  will create jpg scaled image by default

    #
    # Validate options.
    #

    if not opts.quiet:
        logging.root.setLevel(logging.WARNING)
        logger.setLevel(logging.WARNING)
    elif opts.verbose:
        logger.setLevel(logging.DEBUG)
        logging.root.setLevel(logging.DEBUG)
    logger.debug("====> validating options")

    magick.set_path(opts.magick_path)

    if opts.pil is None and opts.old_magick is None :
        opts.pil = 1

    if opts.templates:
        opts.templates = op.expanduser(opts.templates)

    if (opts.magick_path or opts.old_magick is not None) and opts.no_magick:
        logger.error("Ambiguous options, use Magick or not?")
        sys.exit(1)

    try:
        opts.thumb_size = int(opts.thumb_size)
        if opts.thumb_size <= 0:
            raise ValueError()
    except ValueError:
        logger.error("Illegal thumbnail size.")
        sys.exit(1)

    try:
        opts.scaled_size = int(opts.scaled_size)
        if opts.scaled_size <= 0:
            raise ValueError()
    except ValueError:
        logger.error("Illegal scaled image size.")
        sys.exit(1)

    if opts.thumb_quality:
        try:
            opts.thumb_quality = int(opts.thumb_quality)
        except ValueError:
            logger.error("Illegal thumbnail quality.")
            sys.exit(1)

    if opts.scaled_quality:
        try:
            opts.scaled_quality = int(opts.scaled_quality)
        except ValueError:
            logger.error("Illegal scaled Image quality.")
            sys.exit(1)

    if opts.ignore_pattern:
        # pre-compile ignore re for efficiency
        opts.ignore_re = re.compile(opts.ignore_pattern)

    if opts.repn_affinity:
        res = []
        for r in opts.repn_affinity.split(','):
            res.append(re.compile(r))
        opts.repn_affinity = res
    else:
        opts.repn_affinity = []

    if len([_f for _f in [opts.out_along, opts.out_subdirs,
                          opts.out_onedir] if _f]) > 1:
        logger.error("Make up your mind, which outputs?")
        sys.exit(1)
    elif  len([_f for _f in [opts.out_along, opts.out_subdirs,
                           opts.out_onedir] if _f]) == 0:
        opts.out_subdirs = 1  # Default

    #
    # initialize global constants
    #
    cidxext = ".cidx"

    global index_fn, dirindex_fn, dirattr_fn
    global allindex_fn, allcidx_fn, trackindex_fn, sortindex_fn, css_fn, gallery_fn, zipjs_fn, photojs_fn
    index_fn = "index" + opts.htmlext
    dirindex_fn = "dirindex" + opts.htmlext
    dirattr_fn = config.CommentFile  # "dir" + opts.attrext
    allindex_fn = "allindex" + opts.htmlext
    allcidx_fn = "allindex" + cidxext
    trackindex_fn = "trackindex-%s" + opts.htmlext
    sortindex_fn = "sortindex" + opts.htmlext
    css_fn = 'style.css'
    gallery_fn = 'gallery.js'
    zipjs_fn = 'zip.js'
    photojs_fn = 'photo.js'

    opts.root = os.path.normpath(opts.root)
    if not os.path.exists(opts.root) or not os.path.isdir(opts.root):
        logger.error(" root %s doesn't exist." , opts.root)
        sys.exit(1)

    if opts.magick_path:
        opts.magick_path = normpath(opts.magick_path)
        if not os.path.exists(opts.magick_path) or not os.path.isdir(opts.magick_path):
            logger.error("magick-path %s is invalid.", opts.magick_path)
            sys.exit(1)

    # Find and process list of images, reading necessary information for each
    # image.
    logger.info("====> gathering image list and attributes files")

    rootdir = Directory("", None, opts.root)

    # compute pathnames and some global variables
    allimages = rootdir.get_all_images()
    alldirs = rootdir.get_all_dirs()
    trackmap = computeTrackmap(allimages)
    tracks = list(trackmap.keys())
    tracks.sort()
    trackindex_fns = {}
    for t in tracks:
        trackindex_fns[t] = trackindex_fn % t

    def compDirName(directory):
        directory._pagefn = join(directory._path, dirindex_fn)
    rootdir.visit(compDirName)

    for i in allimages:
        i._pagefn = join(i._dir._path, i._base + opts.htmlext)
        i._thumbfn = join(i._dir._path,
                              i._base + opts.separator + opts.thumb_sfx)
        i._scaledfn = join(i._dir._path,
                              i._base + opts.separator + opts.scaled_sfx)

    if opts.out_subdirs:

        htmldir = 'html'
        thumbdir = 'thumb'
        scaleddir = 'scaled'

        allindex_fn = prepend(allindex_fn, htmldir)
        allcidx_fn = prepend(allcidx_fn, htmldir)
        sortindex_fn = prepend(sortindex_fn, htmldir)
        css_fn = prepend(css_fn, htmldir)
        gallery_fn = prepend(gallery_fn, htmldir)
        zipjs_fn = prepend(zipjs_fn, htmldir)
        photojs_fn = prepend(photojs_fn, htmldir)
        for t in tracks:
            trackindex_fns[t] = prepend(trackindex_fns[t], htmldir)

        # Locally defined function
        def prepend_dir_visitor(directory):
            directory._pagefn = prepend(directory._pagefn, htmldir)
        rootdir.visit(prepend_dir_visitor)

        for i in allimages:
            i._pagefn = prepend(i._pagefn, htmldir)
            i._thumbfn = prepend(i._thumbfn, thumbdir)
            i._scaledfn = prepend(i._scaledfn, scaleddir)

    elif opts.out_onedir:
        singledir = 'html'

        allindex_fn = os.path.join(singledir, allindex_fn)
        allcidx_fn = os.path.join(singledir, allcidx_fn)
        sortindex_fn = os.path.join(singledir, sortindex_fn)
        css_fn = os.path.join(singledir, css_fn)
        gallery_fn = os.path.join(singledir, gallery_fn)
        zipjs_fn = os.path.join(singledir, zipjs_fn)
        photojs_fn = os.path.join(singledir, photojs_fn)
        for t in tracks:
            trackindex_fns[t] = os.path.join(singledir, trackindex_fns[t])

        # Locally defined function
        def prepend_dir_visitor(directory):
            directory._pagefn = os.path.join(singledir, directory._pagefn)

        rootdir.visit(prepend_dir_visitor)

        for i in allimages:
            i._pagefn = os.path.join(singledir, i._pagefn)
            i._thumbfn = os.path.join(singledir, i._thumbfn)
            i._scaledfn = os.path.join(singledir, i._scaledfn)

    #
    # If asked to clean, clean and exit.
    #
    if opts.clean:
        logger.info("====> cleaning up generated files")

        clean(allimages, alldirs)
        logger.info("====> done.")
        sys.exit(0)

    #
    # Read template files.
    #
    logger.info("====> templates input and compilation")

    templates.set_opts(opts)

    #
    # Thumbnail generation.
    #
    logger.info("====> thumbnail generation and sizes computation")

    for img in allimages:
        img.generate_thumbnail()
    #
    # Scaled Image generation.
    #
    logger.info("====> thumbnail generation and sizes computation")

    for img in allimages:
        img.generate_scaled()


    #
    # Execute global rc file.
    #
    logger.info("====> executing global rc file")
    environ = {}
    environ.update(globals())
    environ.update(locals())
    templates.execute(sys.stdout, 'rc', environ)

    #
    # Output directory indexes
    #
    logger.info("==> directory index generation")

    rootdir.visit(walk_for_index, environ)

    #
    # Output track indexes HTML
    #
    logger.info("==> track index generation")

    for track in trackmap.keys():
        fn = trackindex_fns[track]
        environ['dir'] = rootdir
        environ['track'] = track
        logger.info("generating trackindex %s", fn)
        generatePage(fn, 'trackindex', environ)

    #
    # Output global index HTML file and summary text file.
    #
    logger.info("==> global index generation")

    environ['dir'] = rootdir
#    logger.info( "generating allindex", allindex_fn
#    generatePage( allindex_fn, 'allindex', environ )
#    logger.info( "generating sortindex", sortindex_fn
#    generatePage( sortindex_fn, 'sortindex', environ )
    logger.info("generating summary %s", allcidx_fn)
    generateSummary(allcidx_fn, allimages)
    logger.info("generating css file %s", css_fn)
    generatePage(css_fn, 'css', environ)
    for _jsfn, _jscontent in ((gallery_fn, GALLERY_JS), (zipjs_fn, ZIP_JS), (photojs_fn, PHOTO_JS)):
        logger.info("generating js file %s", _jsfn)
        with open(join(opts.root, _jsfn), 'w') as _jsf:
            _jsf.write(_jscontent)

    #
    # Output image HTML files
    #
    logger.info("====> image page generation")

    walk_for_images(rootdir, environ)

    # signal the end
    logger.info("====> done.")


# Run main if loaded as a script
if __name__ == "__main__":
    main()
