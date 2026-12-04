import re

from .common import InfoExtractor
from .youtube import YoutubeIE
from ..utils import orderedSet, unescapeHTML


class DiscogsReleasePlaylistIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?discogs\.com/(?P<type>release|master)/(?P<id>\d+)'
    _TESTS = [{
        'url': 'https://www.discogs.com/release/1-The-Persuader-Stockholm',
        'info_dict': {
            'id': 'release1',
            'title': 'The Persuader - Stockholm',
        },
        'playlist_mincount': 7,
    }, {
        'url': 'https://www.discogs.com/master/113-Vince-Watson-Moments-In-Time',
        'info_dict': {
            'id': 'master113',
            'title': 'Vince Watson - Moments In Time',
        },
        'playlist_mincount': 7,
    }]

    def _real_extract(self, url):
        playlist_id, playlist_type = self._match_valid_url(url).group('id', 'type')
        display_id = f'{playlist_type}{playlist_id}'

        # api.discogs.com returns HTTP 401 without a personal token.
        webpage = self._download_webpage(url, display_id, impersonate='safari')
        title = unescapeHTML(self._og_search_title(webpage, default='') or '')
        title = re.sub(r'\s*[–|].*Discogs\s*$', '', title).strip() or title or None

        video_ids = orderedSet(re.findall(
            r'(?:i\.ytimg\.com/vi|img\.youtube\.com/vi)/([\w-]{11})/', webpage))
        entries = [
            self.url_result(
                f'https://www.youtube.com/watch?v={video_id}', YoutubeIE, video_id)
            for video_id in video_ids
        ]
        return self.playlist_result(entries, display_id, title)
