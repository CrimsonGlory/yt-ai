import re

from .common import InfoExtractor
from .txxx import TxxxIE, get_formats
from ..utils import (
    ExtractorError,
    merge_dicts,
    url_or_none,
    urljoin,
)


class TPornIE(InfoExtractor):
    IE_DESC = 'tporn.xxx'
    _VALID_URL = r'''(?x)
        https?://(?:www\.)?tporn\.(?:xxx|tube)/
        (?:[a-z]{2}/)?video/(?P<id>\d+)(?:/(?P<display_id>[^/?#]+))?
    '''
    _EMBED_HOST_MAP = {
        'videohclips.com': 'hclips.com',
        'videotxxx.com': 'txxx.com',
        'videooxxx.com': 'ooxxx.com',
        'vid-vx.com': 'vxxx.com',
    }
    _TESTS = [{
        'url': 'https://tporn.xxx/en/video/21460153/sofitrolita-private-show-at-03-26-15-08-22-from-chaturbate/',
        'md5': '65ae027905685ab644a9a3c94a6cabd7',
        'info_dict': {
            'id': '21460153',
            'display_id': 'sofitrolita-private-show-at-03-26-15-08-22-from-chaturbate',
            'ext': 'mp4',
            'title': 'Sofitrolita private show at 03/26/15 08:22 from Chaturbate, free Big Tits porno video (Feb 9, 2018)',
            'description': 'md5:5f424be6d489d617b4ea3a17a0f40bd7',
            'thumbnail': r're:https?://.*',
            'duration': 341,
            'timestamp': 1518170499,
            'upload_date': '20180209',
            'view_count': int,
            'like_count': int,
            'dislike_count': int,
            'age_limit': 18,
            'tags': ['Big Tits', 'Blowjob', 'Chaturbate', 'Webcam'],
        },
    }, {
        'url': 'https://tporn.xxx/video/21460153/sofitrolita-private-show-at-03-26-15-08-22-from-chaturbate/',
        'only_matching': True,
    }, {
        'url': 'https://tporn.xxx/ru/video/21460153/sofitrolita-private-show-at-03-26-15-08-22-from-chaturbate/',
        'only_matching': True,
    }, {
        'url': 'https://tporn.tube/en/video/21460153/sofitrolita-private-show-at-03-26-15-08-22-from-chaturbate/',
        'only_matching': True,
    }, {
        'url': 'https://www.tporn.xxx/en/video/21460153/',
        'only_matching': True,
    }]

    def _extract_embed_url(self, webpage, page_url):
        for pattern in (
            r'<[^>]+id=["\']player["\'][^>]+data-src=["\']([^"\']+)',
            r'<[^>]+data-src=["\']([^"\']+)[^>]+id=["\']player["\']',
        ):
            embed = self._html_search_regex(
                pattern, webpage, 'embed url', default=None)
            if embed:
                return url_or_none(urljoin(page_url, embed))
        embed = self._og_search_property('video:url', webpage, default=None)
        if not embed:
            embed = self._search_regex(
                r'"embedUrl"\s*:\s*"(https?://[^"]+)"',
                webpage, 'embed url', default=None)
        return url_or_none(urljoin(page_url, embed)) if embed else None

    def _txxx_host_id(self, embed_url):
        mobj = re.search(
            r'https?://(?:www\.)?(?P<host>[\w.-]+)/(?:embed2?|videos?)[-/](?P<id>\d+)',
            embed_url)
        if not mobj:
            return None, None
        host = self._EMBED_HOST_MAP.get(mobj.group('host'), mobj.group('host'))
        if host not in TxxxIE._DOMAINS and host not in self._EMBED_HOST_MAP.values():
            return None, None
        return host, mobj.group('id')

    def _extract_txxx_formats(self, host, txxx_id, video_id):
        video_file = self._download_json(
            f'https://{host}/api/videofile.php', video_id,
            note='Downloading video file info',
            query={'video_id': txxx_id, 'lifetime': '8640000'},
            headers={
                'Referer': f'https://{host}/',
                'X-Requested-With': 'XMLHttpRequest',
            },
            impersonate=True)
        if isinstance(video_file, dict) and video_file.get('error'):
            raise ExtractorError(
                f'{host} said: {video_file["error"]}', expected=True)
        formats = get_formats(host, video_file or [])
        if not formats:
            raise ExtractorError('Unable to extract video formats', expected=True)
        return formats

    def _real_extract(self, url):
        video_id, display_id = self._match_valid_url(url).group('id', 'display_id')
        webpage = self._download_webpage(url, video_id)

        json_ld = self._search_json_ld(
            webpage, video_id, expected_type='VideoObject', default={})
        json_ld.pop('url', None)
        json_ld.pop('ext', None)
        if json_ld.get('tags'):
            json_ld['tags'] = [t.strip() for t in json_ld['tags'] if t and t.strip()]

        title = (
            self._html_search_regex(
                r'<h1[^>]*class="video__title"[^>]*>([^<]+)',
                webpage, 'title', default=None)
            or json_ld.get('title')
            or self._og_search_title(webpage, default=None)
            or self._html_extract_title(webpage))

        embed_url = self._extract_embed_url(webpage, url)
        if not embed_url:
            raise ExtractorError('Unable to extract player embed URL', expected=True)

        host, txxx_id = self._txxx_host_id(embed_url)
        if not host:
            return self.url_result(
                embed_url, video_id=video_id, video_title=title,
                url_transparent=True, display_id=display_id, age_limit=18)

        return merge_dicts(json_ld, {
            'id': video_id,
            'display_id': display_id,
            'title': title,
            'age_limit': 18,
            'formats': self._extract_txxx_formats(host, txxx_id, video_id),
        })
