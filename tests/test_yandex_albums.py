from pathlib import Path
import sys
from threading import RLock
import unittest
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from yandex_web import YandexWeb


class SavedAlbumsTests(unittest.TestCase):
    def setUp(self):
        self.player = YandexWeb.__new__(YandexWeb)
        self.player.lock = RLock()
        self.player.closed = False
        self.player.uid = '42'
        self.player.api = Mock()

    def test_resolves_liked_ids_and_preserves_collection_order(self):
        self.player.api.call.side_effect = [
            [{'id': 7}, {'album': {'id': 8, 'title': 'Inline'}}, {'id': '9'}, {'id': 10}, {'id': 11}],
            [{'id': 11, 'title': 'Last'}, {'id': 10, 'title': 'Show', 'type': 'podcast'},
             {'id': '7', 'title': 'First', 'coverUri': 'covers/%%'}],
        ]
        result = self.player.request('browse', category='albums')
        self.assertEqual([item['id'] for item in result['items']], ['7', '8', '11'])
        self.assertEqual(result['items'][0]['image'], 'https://covers/400x400')
        self.assertIsNone(result['next'])
        self.assertEqual(self.player.api.call.call_args_list, [
            call('users/42/likes/albums'), call('albums', **{'album-ids': '7,9,10,11'}),
        ])

    def test_only_requests_metadata_for_current_page(self):
        refs = [{'id': ident} for ident in range(1, 102)]
        self.player.api.call.side_effect = [refs, [{'id': 1, 'title': 'First'}],
                                            refs, [{'id': 101, 'title': 'Last'}]]
        first = self.player.request('browse', category='albums')
        self.assertEqual(first['next'], 100)
        self.assertEqual(self.player.api.call.call_args.kwargs['album-ids'],
                         ','.join(map(str, range(1, 101))))
        last = self.player.request('browse', category='albums', offset=first['next'])
        self.assertEqual([item['id'] for item in last['items']], ['101'])
        self.assertIsNone(last['next'])
        self.player.api.call.assert_called_with('albums', **{'album-ids': '101'})
