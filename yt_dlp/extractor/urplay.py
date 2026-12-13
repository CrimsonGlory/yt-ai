import json

from .common import InfoExtractor
from ..networking.exceptions import HTTPError
from ..utils import ExtractorError
from ..utils.traversal import traverse_obj


class URPlayIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?ur(?:play|skola)\.se/(?:program|Produkter)/(?P<id>[0-9]+)'
    _GEO_COUNTRIES = ['SE']
    _GEO_BYPASS = False
    _TESTS = [{
        'url': 'https://urplay.se/program/203704-ur-samtiden-livet-universum-och-rymdens-markliga-musik-om-vetenskap-kritiskt-tankande-och-motstand',
        'info_dict': {
            'id': '203704',
            'ext': 'mp4',
            # JSON-LD title when the HTML is reachable; URL slug when Cloudflare blocks urplay.se
            'title': r're:.+',
            'thumbnail': r're:^https?://.*\.(?:png|jpg)',
        }, 'params': {'skip_download': 'm3u8'},
    }, {
        'url': 'https://urplay.se/program/222967-en-foralders-dagbok-mitt-barn-skadar-sig-sjalv',
        'info_dict': {
            'id': '222967',
            'ext': 'mp4',
            'title': r're:.+',
            'thumbnail': r're:^https?://.*\.(?:png|jpg)',
        }, 'params': {'skip_download': 'm3u8'},
    }, {
        'url': 'https://urskola.se/Produkter/190031-Tripp-Trapp-Trad-Sovkudde',
        'info_dict': {
            'id': '190031',
            'ext': 'mp4',
            'title': r're:.+',
            'thumbnail': r're:^https?://.*\.(?:png|jpg)',
        }, 'params': {'skip_download': 'm3u8'},
    }, {
        'url': 'https://urplay.se/program/242932-vulkanernas-krafter-fran-kraftfull-till-forgorande',
        'info_dict': {
            'id': '242932',
            'ext': 'mp4',
            'title': 'Vulkanernas krafter : Från kraftfull till förgörande',
            'description': 'md5:742bb87048e7d5a7f209d28f9bb70ab1',
            'duration': 2613,
            'thumbnail': r're:^https?://.*\.(?:png|jpg)',
            'timestamp': 1763514000,
            'upload_date': '20251119',
        },
        'params': {'skip_download': 'm3u8'},
        'skip': 'geo-restricted to Sweden; media-api returns HTTP 403 outside SE',
    }]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        url = url.replace('skola.se/Produkter', 'play.se/program')

        # urplay.se HTML is a Cloudflare managed challenge from some IPs; media-api is not.
        webpage = self._download_webpage(url, video_id, fatal=False, errnote=False) or ''
        metadata = self._search_json_ld(
            webpage, video_id, expected_type='VideoObject', default={}) if webpage else {}

        try:
            sources = self._download_json(
                f'https://media-api.urplay.se/config-streaming/v1/urplay/sources/{video_id}', video_id)
        except ExtractorError as e:
            if isinstance(e.cause, HTTPError) and e.cause.status == 403:
                message = traverse_obj(e.cause.response.read(), ({json.loads}, 'message', {str.lower}))
                if message and 'sweden' in message:
                    self.raise_geo_restricted(countries=self._GEO_COUNTRIES)
            raise

        formats, subtitles = self._extract_m3u8_formats_and_subtitles(sources['sources']['hls'], video_id, 'mp4')

        if not metadata.get('title'):
            slug = self._search_regex(
                rf'/(?:program|Produkter)/{video_id}-([^/?#]+)', url, 'title', default=None)
            if slug:
                metadata['title'] = slug.replace('-', ' ')

        if not metadata.get('thumbnail'):
            metadata['thumbnail'] = f'https://assets.ur.se/id/{video_id}/images/1_hd.jpg'

        return {
            'id': video_id,
            'formats': formats,
            'subtitles': subtitles,
            **metadata,
        }
