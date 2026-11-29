import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

NODE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(NODE / 'tools'), str(NODE / 'vendor-port/tools')]
import b4_swd_install as installer
import vendor_stream


class R129Tests(unittest.TestCase):
    def setUp(self):
        self.auth = json.loads((NODE / 'vendor-port/tools/r129-s0-authorization.example.json').read_bytes())
        self.site = self.auth['site']

    def test_template_cannot_execute(self):
        with self.assertRaisesRegex(ValueError, 'OWNER_AUTH'):
            installer.authorize(self.auth)

    def test_wiring(self):
        for ttl in (self.site['USB_TTL'], 'disconnected'):
            for pads in ('none', 'pads_on_skin_all_leads_off'):
                self.assertTrue(installer.site_ready('B', dict(self.site, USB_TTL=ttl, electrodes_on_person=pads),
                                                     installer.R129_SCOPE))
        for pads in ('pads_on_skin_leads_on', 'connected'):
            self.assertFalse(installer.site_ready('B', dict(self.site, electrodes_on_person=pads), installer.R129_SCOPE))
        for key in self.site:
            self.assertFalse(installer.site_ready('B', dict(self.site, **{key: 'unknown'}), installer.R129_SCOPE))
        self.assertFalse(installer.site_ready('C', self.site, installer.R129_SCOPE))
        self.assertFalse(installer.site_ready('B', self.site, installer.SCOPE))

    def test_package_binding(self):
        auth = dict(self.auth, enabled=True, owner_approved=True, expires_unix=installer.time.time()+60,
                    package='mock', tools_sha256=installer.bindings(), DLL_sha256=installer.raw.DLL_SHA,
                    installed_full_sha256='e'*64)
        m = dict(board_role='B', candidate_sha256=installer.R129_V1, sectors=[0, 1],
                 options_write_allowed=False, unlock_or_mass_erase_allowed=False,
                 files={'expected-full-private.bin': {'sha256': 'e'*64},
                        'before-full-private.bin': {'sha256': installer.R125_K5_FULL}})
        with patch.object(installer.package, 'load_package', return_value=(m, {})):
            for phase in ('install', 'restore'):
                self.assertEqual(installer.authorize(dict(auth, phase=phase))[0], m)
            with patch.dict(m, sectors=[0, 1, 2]), self.assertRaisesRegex(ValueError, 'SECTOR_SCOPE'):
                installer.authorize(auth)
            with patch.dict(m['files']['before-full-private.bin'], sha256='f'*64), self.assertRaisesRegex(ValueError, 'K5_DRIFT'):
                installer.authorize(auth)
            with patch.dict(m, candidate_sha256='a'*64), self.assertRaisesRegex(ValueError, 'V1_OR_K5_DRIFT'):
                installer.authorize(dict(auth, candidate_sha256='a'*64))

    def test_last_v1_frame_across_all_splits(self):
        frame = b'B:        1A:        2C:  60.00R:C00000000001000002FFFF'
        for i in range(len(frame)):
            parsed, _, used = vendor_stream.parse(frame[:i])
            self.assertFalse(parsed)
            parsed, junk, used = vendor_stream.parse(frame[used:])
            self.assertEqual(([s['seq'] for s in parsed], junk, used), ([65535], 0, len(frame)))
