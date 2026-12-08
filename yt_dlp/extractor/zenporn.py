import re

from .common import InfoExtractor
from .txxx import TxxxIE, get_formats
from ..utils import (
    ExtractorError,
    merge_dicts,
    url_or_none,
    urljoin,
)


class ZenPornIE(InfoExtractor):
    IE_DESC = 'zenporn.com'
    _VALID_URL = r'''(?x)
        https?://(?:www\.)?zenporn\.com/
        (?:[a-z]{2}/)?video/(?P<id>\d+)(?:/(?P<display_id>[^/?#]+))?
    '''
    _EMBED_HOST_MAP = {
        'videohclips.com': 'hclips.com',
        'videotxxx.com': 'txxx.com',
        'videooxxx.com': 'ooxxx.com',
        'vid-vx.com': 'vxxx.com',
    }
    _TESTS = [{
        'url': 'https://zenporn.com/ja/video/6351095/sofitrolita-dilettante-record-07-03-15-on-22-53-from-chaturbate/',
        'md5': '42b2886b7c8e35db885ae5c93eb80ffb',
        'info_dict': {
            'id': '6351095',
            'display_id': 'sofitrolita-dilettante-record-07-03-15-on-22-53-from-chaturbate',
            'ext': 'mp4',
            'title': 'sofitrolita dilettante record 07/03/15 on 22:53 from Chaturbate',
            'description': 'md5:68ba56ec26d9b807eb4d62c26c34a6c4',
            'thumbnail': r're:https?://.*',
            'duration': 839,
            'timestamp': 1629526567,
            'upload_date': '20210821',
            'view_count': int,
            'like_count': int,
            'dislike_count': int,
            'uploader': 'Admin',
            'age_limit': 18,
        },
    }, {
        'url': 'https://zenporn.com/video/6351095/sofitrolita-dilettante-record-07-03-15-on-22-53-from-chaturbate/',
        'only_matching': True,
    }, {
        'url': 'https://zenporn.com/en/video/6351095/sofitrolita-dilettante-record-07-03-15-on-22-53-from-chaturbate/',
        'only_matching': True,
    }, {
        'url': 'https://www.zenporn.com/ja/video/6351095/',
        'only_matching': True,
    }, {
        'url': 'https://zenporn.com/video/15627016/desi-bhabi-ki-chudai',
        'only_matching': True,
    }]

    def _extract_embed_url(self, webpage, page_url):
        embed = self._search_regex(
            r'var\s+embed\s*=\s*["\']([^"\']+)["\']',
            webpage, 'embed url', default=None)
        if not embed:
            for pattern in (
                r'<[^>]+id=["\']player["\'][^>]+data-src=["\']([^"\']+)',
                r'<[^>]+data-src=["\']([^"\']+)[^>]+id=["\']player["\']',
            ):
                embed = self._html_search_regex(
                    pattern, webpage, 'embed url', default=None)
                if embed:
                    break
        if not embed:
            embed = self._og_search_property('video:url', webpage, default=None)
        if not embed:
            embed = self._search_regex(
                r'"embedUrl"\s*:\s*"(https?://[^"]+|https?:\\/\\/[^"]+)"',
                webpage, 'embed url', default=None)
            if embed:
                embed = embed.replace('\\/', '/')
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
