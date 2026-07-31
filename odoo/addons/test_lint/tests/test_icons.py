# Part of Odoo. See LICENSE file for full copyright and licensing details.

import os
import re

from lxml import etree

from odoo.modules import Manifest
from odoo.tests import tagged

from . import lint_case

# matches the `fa` and `fa-*` classes of the FontAwesome icon set
FA_CLASS_RE = re.compile(r'(?<![\w-])fa(?:-[\w-]+)*(?![\w-])')

# `oi` alone flags an element as an Odoo icon, and a limited set of `oi-*`
# classes are still supported to tweak how it is rendered (sizing, animations,
# stacking, ...). Any other `oi-*` class is an obsolete icon-name class, which
# must be replaced by the `data-icon` attribute.
OI_MODIFIERS = ('filled', 'fw', 'stack', 'pulse', 'spin', 'rotate', 'flip', 'sm', 'lg', r'\d{1,2}x')
OBSOLETE_OI_CLASS_RE = re.compile(r'(?<![\w-])oi-(?!%s)[\w-]+' % '|'.join(OI_MODIFIERS))

# Files still setting icons through classes in their templates/views.
# Do NOT add new entries: icons must be set through the `data-icon` attribute
# (e.g. `<i class="oi" data-icon="person"/>`), and entries should be removed
# from this list as they get ported.
ICON_CLASSES_WHITELIST = {
    'spreadsheet/static/src/o_spreadsheet/o_spreadsheet.xml',
}


@tagged('at_install', '-post_install')
class TestIcons(lint_case.LintCase):

    def iter_module_xml_files(self):
        """ Yields ``(module_relative_path, absolute_path)`` for every xml file
        of every available addon.
        """
        for manifest in Manifest.all_addon_manifests():
            for root, dirs, fnames in os.walk(manifest.path):
                dirs[:] = [d for d in dirs if d != 'node_modules']
                for fname in fnames:
                    if fname.endswith('.xml'):
                        path = os.path.join(root, fname)
                        relpath = os.path.relpath(path, manifest.path)
                        yield f'{manifest.name}/{relpath.replace(os.sep, "/")}', path

    def iter_icon_values(self, path):
        """ Yields the values of every attribute able to set an icon on an
        element of the given xml file: the class-setting ones (``class``,
        ``t-att-class``, ``t-attf-class``, ...), the ``icon`` ones (``icon``,
        ``t-att-icon``, ...) and the classes set through
        ``<attribute name="class">`` view inheritance.
        """
        try:
            tree = etree.parse(path)
        except etree.XMLSyntaxError:
            return  # invalid xml files are the concern of other tests
        for element in tree.iter(etree.Element):
            for name, value in element.attrib.items():
                if name.endswith(('class', 'icon')):
                    yield value
            if element.tag == 'attribute' and (element.get('name') or '').endswith(('class', 'icon')):
                yield element.text or ''
                yield element.get('add') or ''
                yield element.get('remove') or ''

    def test_no_icon_classes(self):
        """ Test that no icon is set through a class in xml files """
        for relpath, path in self.iter_module_xml_files():
            if relpath in ICON_CLASSES_WHITELIST:
                continue
            found = set()
            for value in self.iter_icon_values(path):
                found.update(FA_CLASS_RE.findall(value))
                found.update(OBSOLETE_OI_CLASS_RE.findall(value))
            with self.subTest(file=relpath):
                self.assertFalse(
                    found,
                    f"Obsolete icon class(es) {', '.join(sorted(found))} found in {path}.\n"
                    "Do not set icons through classes: use the Odoo icon set through the "
                    '`data-icon` attribute instead, e.g. `<i class="oi" data-icon="person"/>`.',
                )
