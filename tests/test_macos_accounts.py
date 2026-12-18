import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from accounts import Accounts


class SiteAccounts(unittest.TestCase):
    @patch('sys.platform', 'darwin')
    def test_sites_require_account_evidence_and_keep_distinct_sessions(self):
        sites = {name: Mock(webkit=True, connected=True, checking_since=None, error='',
                            state={'title':'Guest playback', 'ready':True, 'authorized':False})
                 for name in ('vk-music', 'soundcloud')}
        accounts = Accounts(None, Mock(), Mock(), Mock(), Mock(), sites=sites)
        self.addCleanup(accounts.close)
        accounts.refresh()
        for name, player in sites.items():
            player.ensure_started.assert_called_once()
            self.assertFalse(accounts.state(name)['ready'])
            accounts.connect(name)
            player.action.assert_called_once_with('login')
        sites['soundcloud'].state['authorized'] = True
        accounts.update([])
        sites['soundcloud'].action.assert_called_with('hide')
        self.assertTrue(accounts.state('soundcloud')['ready'])
        self.assertFalse(accounts.state('vk-music')['ready'])
        self.assertTrue(accounts.pending['vk-music'])
        self.assertFalse(accounts.state('youtube').get('unavailable'))
