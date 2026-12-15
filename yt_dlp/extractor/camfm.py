import re

from .common import InfoExtractor
from ..utils import (
    clean_html,
    get_element_by_class,
    get_elements_by_class,
    join_nonempty,
    traverse_obj,
    unified_timestamp,
    urljoin,
)


class CamFMShowIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?camfm\.co\.uk/shows/(?P<id>[^/]+)'
    _TESTS = [{
        'playlist_mincount': 5,
        'url': 'https://camfm.co.uk/shows/soul-mining/',
        'skip': 'video gone',
        'info_dict': {
            'id': 'soul-mining',
            'thumbnail': 'md5:6a873091f92c936f23bdcce80f75e66a',
            'title': 'Soul Mining',
            'description': 'Telling the stories of jazz, funk and soul from all corners of the world.',
        },
    }]

    def _real_extract(self, url):
        show_id = self._match_id(url)
        page = self._download_webpage(url, show_id)

        return {
            '_type': 'playlist',
            'id': show_id,
            'entries': [self.url_result(urljoin('https://camfm.co.uk', i), CamFMEpisodeIE)
                        for i in re.findall(r"javascript:popup\('(/player/[^']+)', 'listen'", page)],
            'thumbnail': urljoin('https://camfm.co.uk', self._search_regex(
                r'<img[^>]+class="thumb-expand"[^>]+src="([^"]+)"', page, 'thumbnail', fatal=False)),
            'title': self._html_search_regex('<h1>([^<]+)</h1>', page, 'title', fatal=False),
            'description': clean_html(get_element_by_class('small-12 medium-8 cell', page)),
        }


class CamFMEpisodeIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?camfm\.co\.uk/player/(?P<id>[^/]+)'
    _TESTS = [{
        'url': 'https://camfm.co.uk/player/53555',
        'md5': 'fac3dbe238d5454e7ffa7269710a8f26',
        'info_dict': {
            'id': '53555',
            'title': 'Air Traffic Control - 21:00 Mon 14/12/2026',
            'ext': 'mp3',
            'upload_date': '20261214',
            'description': 'Radio static and airport ambience.',
            'timestamp': 1797282000,
            'series': 'Air Traffic Control',
            'thumbnail': 'https://camfm.co.uk/media/shows/sha1/5b73d39b94c79a754037ad64ba1fb586c9560863.jpg',
            'categories': ['Experimental/Unsigned'],
            'was_live': True,
        },
    }, {
        'url': 'https://camfm.co.uk/player/53361',
        'skip': 'video gone',
        'md5': '3be6344f87f26277e8dc6e8a6d0d67cd',
        'info_dict': {
            'id': '53361',
            'title': 'The Zander Hour - 09:00 Wed 04/11/2026',
            'ext': 'mp3',
            'upload_date': '20261104',
            'description': "It's his hour!",
            'timestamp': 1793782800,
            'series': 'The Zander Hour',
            'thumbnail': 'https://camfm.co.uk/media/shows/sha1/e7ef5d30dfb64833e6a4d58d84cca3db7a9cc9d3.jpg',
            'categories': ['Arts'],
            'was_live': True,
        },
    }, {
        'url': 'https://camfm.co.uk/player/52755',
        'skip': 'video gone',
        'md5': '6e75be7f1dddaef51b376c92748c7b77',
        'info_dict': {
            'id': '52755',
            'title': 'Desi Beats - 18:00 Thu 01/10/2026',
            'ext': 'mp3',
            'upload_date': '20261001',
            'description': 'md5:af3407103f1b092f35356ac94514dfba',
            'timestamp': 1790877600,
            'series': 'Desi Beats',
            'thumbnail': 'https://camfm.co.uk/media/shows/sha1/b58363b599a725c33be5607fd4653b46329e7dd3.jpg',
            'categories': ['World/Folk/Jazz'],
            'was_live': True,
        },
    }, {
        'url': 'https://camfm.co.uk/player/52583',
        'skip': 'video gone',
        'md5': 'e5dd6563f190a8f9ca5dd31f54802876',
        'info_dict': {
            'id': '52583',
            'title': 'Simon Ruggles - The Big Noise - 22:00 Wed 26/08/2026',
            'ext': 'mp3',
            'upload_date': '20260826',
            'description': 'md5:c4c5d6e58ea38ff40dd82bcb9186bf4a',
            'timestamp': 1787781600,
            'series': 'Simon Ruggles - The Big Noise',
            'thumbnail': 'https://camfm.co.uk/media/shows/sha1/4d97ec515376df4709c093ff1fcbb34c102d6649.jpg',
            'categories': ['Entertainment'],
            'was_live': True,
        },
    }, {
        'url': 'https://camfm.co.uk/player/43336',
        'skip': 'Episode gone',
        'info_dict': {
            'id': '43336',
            'title': 'AITAA: Am I the Agony Aunt? - 19:00 Tue 16/05/2023',
            'ext': 'mp3',
            'upload_date': '20230516',
            'description': 'md5:f165144f94927c0f1bfa2ee6e6ab7bbf',
            'timestamp': 1684263600,
            'series': 'AITAA: Am I the Agony Aunt?',
            'thumbnail': 'md5:5980a831360d0744c3764551be3d09c1',
            'categories': ['Entertainment'],
        },
    }]

    def _real_extract(self, url):
        episode_id = self._match_id(url)
        page = self._download_webpage(url, episode_id)
        audios = self._parse_html5_media_entries('https://audio.camfm.co.uk', page, episode_id)

        caption = get_element_by_class('caption', page)
        series = clean_html(re.sub(r'<span[^<]+<[^<]+>', '', caption))

        card_section = get_element_by_class('card-section', page)
        date = self._html_search_regex('>Aired at ([^<]+)<', card_section, 'air date', fatal=False)

        return {
            'id': episode_id,
            'title': join_nonempty(series, date, delim=' - '),
            'formats': traverse_obj(audios, (..., 'formats', ...)),
            'timestamp': unified_timestamp(date),  # XXX: Does not account for UK's daylight savings
            'series': series,
            'description': clean_html(re.sub(r'<b>[^<]+</b><br[^>]+/>', '', card_section)),
            'thumbnail': urljoin('https://camfm.co.uk', self._search_regex(
                r'<div[^>]+class="cover-art"[^>]+style="[^"]+url\(\'([^\']+)',
                page, 'thumbnail', fatal=False)),
            'categories': get_elements_by_class('label', caption),
            'was_live': True,
        }
