import itertools

from .common import InfoExtractor
from ..networking import Request
from ..networking.exceptions import HTTPError
from ..utils import ExtractorError, clean_html, traverse_obj, unescapeHTML, unified_strdate


class RadioKapitalBaseIE(InfoExtractor):
    def _call_api(self, resource, video_id, note='Downloading JSON metadata', qs={}):
        # api.radiokapital.pl often takes 40-50s; the default 20s socket timeout
        # aborts the request before WordPress REST responds.
        try:
            return self._download_json(
                Request(
                    f'https://api.radiokapital.pl/wp-json/kapital/v1/{resource}',
                    extensions={'timeout': 90}),
                video_id, note=note, query=qs)
        except ExtractorError as e:
            if isinstance(e.cause, HTTPError) and e.cause.status in (500, 502, 503, 504):
                return None
            raise

    def _next_state(self, url, video_id):
        cache = getattr(self, '_rk_next_state', None)
        if cache is None:
            self._rk_next_state = cache = {}
        if url not in cache:
            webpage = self._download_webpage(url, video_id)
            cache[url] = traverse_obj(
                self._search_nextjs_data(webpage, video_id, default={}),
                ('props', 'pageProps', 'initialState', {dict})) or {}
        return cache[url]

    def _parse_episode(self, data):
        mixcloud_url = traverse_obj(data, ('mixcloud_url', {str}))
        if not mixcloud_url:
            return None
        return {
            '_type': 'url_transparent',
            'url': mixcloud_url,
            'ie_key': 'Mixcloud',
            'title': unescapeHTML(data.get('title')),
            'description': clean_html(data.get('content')),
            'tags': traverse_obj(data, ('tags', ..., 'name', {unescapeHTML})),
            'release_date': unified_strdate(data.get('published')),
            'series': traverse_obj(data, ('show', 'title')),
        }


class RadioKapitalIE(RadioKapitalBaseIE):
    IE_NAME = 'radiokapital'
    _VALID_URL = r'https?://(?:www\.)?radiokapital\.pl/shows/[a-z\d-]+/(?P<id>[a-z\d-]+)'

    _TESTS = [{
        'url': 'https://radiokapital.pl/shows/bez-cisnienia/odc-65-czynnik-psi',
        'md5': '0d58cfba527098d258c7f6cf47c5360f',
        'info_dict': {
            'id': 'radiokapital_radio-kapitał-bez-ciśnienia-odc65-czynnik-psi-2026-08-24',
            'ext': 'm4a',
            'title': 'ODC.65 Czynnik PSI',
            'description': 'md5:9259e4393b50096ebc09bfa53a2e771f',
            'uploader': 'Radio Kapitał',
            'uploader_id': 'radiokapital',
            'uploader_url': 'https://www.mixcloud.com/radiokapital/',
            'timestamp': 1787580000,
            'upload_date': '20260824',
            'release_date': '20260824',
            'duration': 3601,
            'series': 'bez ciśnienia',
            'comment_count': int,
            'view_count': int,
            'like_count': int,
            'repost_count': int,
            'thumbnail': r're:https?://.*',
            'tags': ['bass', 'breaks', 'glitch', 'trip hop'],
        },
        'params': {'format': 'http'},
    }, {
        'url': 'https://radiokapital.pl/shows/tutaj-sa-smoki/5-its-okay-to-be-immaterial',
        'skip': 'video gone',
        'info_dict': {
            'id': 'radiokapital_radio-kapitał-tutaj-są-smoki-5-its-okay-to-be-immaterial-2021-05-20',
            'ext': 'm4a',
            'title': '#5: It’s okay to\xa0be\xa0immaterial',
            'description': 'md5:2499da5fbfb0e88333b7d37ec8e9e4c4',
            'uploader': 'Radio Kapitał',
            'uploader_id': 'radiokapital',
            'timestamp': 1621640164,
            'upload_date': '20210521',
        },
    }]

    def _real_extract(self, url):
        video_id = self._match_id(url)

        episode = self._call_api(f'episodes/{video_id}', video_id)
        if not episode:
            episode = traverse_obj(self._next_state(url, video_id), ('episode', 'data', {dict}))
        if not episode:
            raise ExtractorError('Unable to download episode metadata', expected=True)
        parsed = self._parse_episode(episode)
        if not parsed:
            raise ExtractorError('No Mixcloud URL in episode metadata', expected=True)
        return parsed


class RadioKapitalShowIE(RadioKapitalBaseIE):
    IE_NAME = 'radiokapital:show'
    _VALID_URL = r'https?://(?:www\.)?radiokapital\.pl/shows/(?P<id>[a-z\d-]+)/?(?:$|[?#])'

    _TESTS = [{
        'url': 'https://radiokapital.pl/shows/wesz',
        'info_dict': {
            'id': '100',
            'title': 'WĘSZ',
            'description': 'md5:5f76d18d560cb14663e4f1ea02003bac',
        },
        'playlist_mincount': 6,
    }]

    def _get_episode_list(self, series_id, page_no):
        return self._call_api(
            'episodes', series_id,
            f'Downloading episode list page #{page_no}', qs={
                'show': series_id,
                'page': page_no,
            })

    def _entries(self, series_id, url):
        episode_list = self._get_episode_list(series_id, 1)
        if episode_list:
            for page_no in itertools.count(1):
                if page_no > 1:
                    episode_list = self._get_episode_list(series_id, page_no)
                    if not episode_list:
                        break
                yield from filter(None, (self._parse_episode(ep) for ep in episode_list.get('items') or []))
                if episode_list.get('next') is None:
                    break
            return
        items = traverse_obj(self._next_state(url, series_id), ('episodes', 'items', ..., {dict}))
        yield from filter(None, map(self._parse_episode, items))

    def _real_extract(self, url):
        series_id = self._match_id(url)

        show = self._call_api(f'shows/{series_id}', series_id, 'Downloading show metadata')
        if not show:
            show = traverse_obj(self._next_state(url, series_id), ('show', {dict})) or {}
        show_id = show.get('id')
        if show_id is None:
            raise ExtractorError('Unable to download show metadata', expected=True)
        return {
            '_type': 'playlist',
            'entries': self._entries(series_id, url),
            'id': str(show_id),
            'title': show.get('title'),
            'description': clean_html(show.get('content')),
        }
