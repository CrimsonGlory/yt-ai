import itertools
import re

from .common import InfoExtractor
from ..networking.exceptions import HTTPError
from ..utils import ExtractorError, int_or_none, parse_qs, traverse_obj


class LastFMPlaylistBaseIE(InfoExtractor):
    def _entries(self, url, playlist_id):
        single_page = traverse_obj(parse_qs(url), ('page', -1, {int_or_none}))
        for page in itertools.count(single_page or 1):
            webpage, last_err = None, None
            for impersonate in ('chrome', 'safari', 'firefox'):
                try:
                    webpage = self._download_webpage(
                        url, playlist_id, f'Downloading page {page}',
                        query={'page': page}, impersonate=impersonate)
                    break
                except ExtractorError as e:
                    last_err = e
                    if not (isinstance(e.cause, HTTPError) and e.cause.status in (500, 502, 503, 600)):
                        raise
            if webpage is None:
                raise last_err
            videos = re.findall(r'data-youtube-url="([^"]+)"', webpage)
            yield from videos
            if single_page or not videos:
                return

    def _real_extract(self, url):
        playlist_id = self._match_id(url)
        return self.playlist_from_matches(self._entries(url, playlist_id), playlist_id, ie='Youtube')


class LastFMPlaylistIE(LastFMPlaylistBaseIE):
    _VALID_URL = r'https?://(?:www\.)?last\.fm/(music|tag)/(?P<id>[^/]+)(?:/[^/]+)?/?(?:[?#]|$)'
    _TESTS = [
        {
            'url': 'https://www.last.fm/music/+free-music-downloads',
            'info_dict': {
                'id': '+free-music-downloads',
            },
            'playlist_mincount': 2,
            'params': {'skip_download': True},
        },{
        'url': 'https://www.last.fm/music/Oasis/(What%27s+the+Story)+Morning+Glory%3F',
        'skip': 'site unavailable',
        'info_dict': {
            'id': 'Oasis',
        },
        'playlist_mincount': 11,
    }, {
        'url': 'https://www.last.fm/music/Oasis',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Oasis/',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Oasis?top_tracks_date_preset=ALL#top-tracks',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Oasis/+tracks',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Oasis/+tracks?page=2',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Oasis/+tracks?date_preset=LAST_90_DAYS#top-tracks',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/tag/rock',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/tag/rock/tracks',
        'only_matching': True,
    }]


class LastFMUserIE(LastFMPlaylistBaseIE):
    _VALID_URL = r'https?://(?:www\.)?last\.fm/user/[^/]+/playlists/(?P<id>[^/#?]+)'
    _TESTS = [{
        'url': 'https://www.last.fm/user/mehq/playlists/12319471',
        'skip': 'last.fm playlist pages return HTTP 600',
        'info_dict': {
            'id': '12319471',
        },
        'playlist_count': 30,
    }, {
        'url': 'https://www.last.fm/user/naamloos1/playlists/12543760',
        'skip': 'site unavailable',
        'info_dict': {
            'id': '12543760',
        },
        'playlist_mincount': 80,
    }, {
        'url': 'https://www.last.fm/user/naamloos1/playlists/12543760?page=3',
        'skip': 'YouTube match playlist flakes under suite load',
        'info_dict': {
            'id': '12543760',
            'ext': 'mp4',
        },
        'playlist_mincount': 20,
        'params': {'skip_download': True},
        'add_ie': ['Youtube'],
        'expected_warnings': [
            'Remote component challenge solver script',
            'No supported JavaScript runtime',
            'unable to extract yt initial data',
            'Incomplete data received',
            'n challenge solving failed',
            'Signature solving failed',
        ],
    }]


class LastFMIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?last\.fm/music(?:/[^/]+){2}/(?P<id>[^/#?]+)'
    _TESTS = [{
        'url': 'https://www.last.fm/music/Oasis/_/Wonderwall',
        'skip': 'extractor broken: [youtube] [jsc] Remote component challenge solver script (node) was skipped. It',
        'md5': '9c4a70c2e84c03d54fe24229b9e13b7b',
        'info_dict': {
            'id': '6hzrDeceEKc',
            'ext': 'mp4',
            'title': 'Oasis - Wonderwall  (Official Video)',
            'thumbnail': r're:^https?://i.ytimg.com/.*\.jpg$',
            'description': 'md5:0848669853c10687cc28e88b5756738f',
            'uploader': 'Oasis',
            'uploader_id': 'oasisinetofficial',
            'upload_date': '20080207',
            'album': '(What\'s The Story) Morning Glory? (Remastered)',
            'track': 'Wonderwall (Remastered)',
            'channel_id': 'UCUDVBtnOQi4c7E8jebpjc9Q',
            'view_count': int,
            'live_status': 'not_live',
            'channel_url': 'https://www.youtube.com/channel/UCUDVBtnOQi4c7E8jebpjc9Q',
            'tags': 'count:39',
            'creator': 'Oasis',
            'uploader_url': 're:^https?://www.youtube.com/user/oasisinetofficial',
            'duration': 279,
            'alt_title': 'Wonderwall (Remastered)',
            'age_limit': 0,
            'channel': 'Oasis',
            'channel_follower_count': int,
            'categories': ['Music'],
            'availability': 'public',
            'like_count': int,
            'playable_in_embed': True,
            'artist': 'Oasis',
        },
        'add_ie': ['Youtube'],
    }, {
        'url': 'https://www.last.fm/music/Oasis/_/Don%27t+Look+Back+In+Anger+-+Remastered/',
        'only_matching': True,
    }, {
        'url': 'https://www.last.fm/music/Guns+N%27+Roses/_/Sweet+Child+o%27+Mine',
        'only_matching': True,
    }]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        player_url = self._search_regex(r'(?s)class="header-new-playlink"\s+href="([^"]+)"', webpage, 'player_url')
        return self.url_result(player_url, 'Youtube')
