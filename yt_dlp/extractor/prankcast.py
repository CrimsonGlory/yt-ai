import json

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    float_or_none,
    parse_iso8601,
    str_or_none,
    url_or_none,
)
from ..utils.traversal import traverse_obj, value

# Site player srcSafe(): private S3 hosts are rewritten onto the public CDN.
_PRANKCAST_CDN = 'media2.dialtribe.com'
_PRANKCAST_S3_HOSTS = (
    's3.amazonaws.com/dt-prankcastlive',
    'dt-prankcastlive.s3.amazonaws.com',
    'prankcastlive.s3.us-east-1.amazonaws.com',
    'prankcastlive.s3.amazonaws.com',
    's3.us-east-1.amazonaws.com/prankcastlive',
    's3.amazonaws.com/prankcastlive',
)


def _cdn_url(url):
    if not url:
        return url
    for host in _PRANKCAST_S3_HOSTS:
        url = url.replace(host, _PRANKCAST_CDN)
    return url


class PrankCastBaseIE(InfoExtractor):
    def _fetch_post(self, post_id):
        data = self._download_json(
            'https://prankcast.com/api/private/post/select',
            post_id, query={'option': 'id', 'id': post_id})
        if isinstance(data, dict):
            data = [data]
        post = traverse_obj(data, (
            lambda _, v: str_or_none(v.get('post_id')) == str(post_id), {dict}, any))
        if not post:
            raise ExtractorError('Unable to extract post metadata', expected=True)
        return post

    def _extract_post(self, post, video_id, display_id):
        content = traverse_obj(
            self._parse_json(post.get('post_contents_json') or '[]', video_id, fatal=False),
            (0, {dict})) or {}
        info = {
            'id': video_id,
            'display_id': display_id,
            **traverse_obj(post, {
                'title': ('post_title', {str}),
                'description': ('post_body', {str}),
                'tags': ('post_tags', {lambda x: x.split(',') if x else None}, ..., {str.strip}, filter),
                'channel_id': ('user_id', {int}, {str_or_none}),
                'uploader': ('user_name', {str}),
            }),
            **traverse_obj(content, {
                # Cloudinary secure_url currently 401s; public url is the dialtribe CDN.
                'url': (('url', 'secure_url'), {url_or_none}, {_cdn_url}, any),
                'timestamp': ((
                    (('start_date', 'crdate'), {parse_iso8601(delimiter=' ')}),
                    ('created_at', {parse_iso8601}),
                ), any),
                'duration': ('duration', {float_or_none}),
                'categories': ('category', {str}, filter, all, filter),
                'cast': ((
                    {value(post.get('user_name'))},
                    ('guests_json', {json.loads}, ..., 'name'),
                ), {str}, filter),
            }),
        }
        if not info.get('url'):
            info['url'] = f'https://prankcast.com/api/public/v0/post/play.mp4?id={post["post_id"]}'
        return info


class PrankCastIE(PrankCastBaseIE):
    _VALID_URL = r'https?://(?:www\.)?prankcast\.com/[^/?#]+/showreel/(?P<id>\d+)-(?P<display_id>[^/?#]+)'
    _TESTS = [{
        'url': 'https://prankcast.com/Devonanustart/showreel/1561-Beverly-is-back-like-a-heart-attack-',
        'info_dict': {
            'id': '1561',
            'ext': 'mp3',
            'title': 'Beverly is back like a heart attack!',
            'display_id': 'Beverly-is-back-like-a-heart-attack-',
            'timestamp': 1661391575,
            'uploader': 'Devonanustart',
            'channel_id': '4',
            'duration': 7918,
            'cast': ['Devonanustart', 'Phonelosers'],
            'description': '',
            'categories': ['prank'],
            'upload_date': '20220825',
        },
    }, {
        'url': 'https://prankcast.com/phonelosers/showreel/2048-NOT-COOL',
        'info_dict': {
            'id': '2048',
            'ext': 'mp3',
            'title': 'NOT COOL',
            'display_id': 'NOT-COOL',
            'timestamp': 1665028364,
            'uploader': 'phonelosers',
            'channel_id': '6',
            'duration': 4044,
            'cast': ['phonelosers'],
            'description': '',
            'categories': ['prank'],
            'upload_date': '20221006',
        },
    }]

    def _real_extract(self, url):
        video_id, display_id = self._match_valid_url(url).group('id', 'display_id')
        webpage, urlh = self._download_webpage_handle(url, video_id)
        post_id = self._search_regex(
            r'/posts/(\d+)',
            urlh.url or '',
            'post id', default=None) or self._search_regex(
            r'/posts/(\d+)',
            self._og_search_url(webpage, default='') or '',
            'post id', default=None) or self._html_search_regex(
            r'<link[^>]+rel="canonical"[^>]+href="[^"]*/posts/(\d+)',
            webpage, 'post id')
        return self._extract_post(self._fetch_post(post_id), video_id, display_id)


class PrankCastPostIE(PrankCastBaseIE):
    _VALID_URL = r'https?://(?:www\.)?prankcast\.com/[^/?#]+/posts/(?P<id>\d+)-(?P<display_id>[^/?#]+)'
    _TESTS = [{
        'url': 'https://prankcast.com/devonanustart/posts/6214-happy-national-rachel-day-',
        'info_dict': {
            'id': '6214',
            'ext': 'mp3',
            'title': 'Happy National Rachel Day!',
            'display_id': 'happy-national-rachel-day-',
            'timestamp': 1704333938,
            'uploader': 'Devonanustart',
            'channel_id': '4',
            'duration': 13175,
            'cast': ['Devonanustart'],
            'description': '',
            'categories': ['prank call'],
            'upload_date': '20240104',
        },
    }, {
        'url': 'https://prankcast.com/despicabledogs/posts/6217-jake-the-work-crow-',
        'info_dict': {
            'id': '6217',
            'ext': 'mp3',
            'title': 'Jake the Work Crow!',
            'display_id': 'jake-the-work-crow-',
            'timestamp': 1704346592,
            'uploader': 'despicabledogs',
            'channel_id': '957',
            'duration': 263.287,
            'cast': ['despicabledogs'],
            'description': 'https://imgur.com/a/vtxLvKU',
            'upload_date': '20240104',
        },
    }, {
        'url': 'https://prankcast.com/drtomservo/posts/11988-butteye-s-late-night-stank-episode-1-part-1-',
        'info_dict': {
            'id': '11988',
            'ext': 'mp3',
            'title': 'Butteye\'s Late Night Stank Episode 1 (Part 1)',
            'display_id': 'butteye-s-late-night-stank-episode-1-part-1-',
            'timestamp': 1754238686,
            'uploader': 'DrTomServo',
            'channel_id': '136',
            'duration': 2176.464,
            'cast': ['DrTomServo'],
            'description': '',
            'upload_date': '20250803',
        },
    }, {
        'url': 'https://prankcast.com/drtomservo/posts/12105-butteye-s-late-night-stank-episode-08-16-2025-part-2',
        'skip': 'video gone',
        'info_dict': {
            'id': '12105',
            'ext': 'mp3',
            'title': 'Butteye\'s Late Night Stank Episode 08-16-2025 Part 2',
            'display_id': 'butteye-s-late-night-stank-episode-08-16-2025-part-2',
            'timestamp': 1755453505,
            'uploader': 'DrTomServo',
            'channel_id': '136',
            'duration': 19018.392,
            'cast': ['DrTomServo'],
            'description': '',
            'upload_date': '20250817',
        },
    }]

    def _real_extract(self, url):
        video_id, display_id = self._match_valid_url(url).group('id', 'display_id')
        return self._extract_post(self._fetch_post(video_id), video_id, display_id)
