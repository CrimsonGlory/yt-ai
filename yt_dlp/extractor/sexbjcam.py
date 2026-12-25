import re
import urllib.parse

from .common import InfoExtractor
from ..aes import aes_cbc_decrypt_bytes, aes_cbc_encrypt_bytes, unpad_pkcs7
from ..utils import (
    ExtractorError,
    decode_packed_codes,
    determine_ext,
    extract_attributes,
    orderedSet,
    parse_duration,
    parse_iso8601,
    traverse_obj,
    unescapeHTML,
    url_or_none,
    urljoin,
)


class SexBJCamIE(InfoExtractor):
    IE_NAME = 'sexbjcam'
    IE_DESC = 'sexbjcam.com'
    _VALID_URL = r'https?://(?:www\.)?sexbjcam\.com/\d{4}/\d{2}/\d{2}/(?P<id>[^/?#]+)/?'
    _TESTS = [
        {
            'url': 'https://sexbjcam.com/2026/09/26/kbj26092657_jubin777_20260816/',
            'md5': 'da28a8f32a061358495a8077c8756556',
            'info_dict': {
                'id': 'kbj26092657_jubin777_20260816',
                'ext': 'mp4',
                'title': 'kbj26092657_jubin777_20260816',
                'description': 'kbj26092657_jubin777_20260816',
                'thumbnail': r're:https?://sexbjcam\.com/wp-content/uploads/.+\.jpg',
                'duration': 3840,
                'timestamp': 1790389307,
                'upload_date': '20260926',
                'cast': ['jubin777'],
                'categories': ['KOREAN BJ'],
                'tags': ['PandaTV'],
                'age_limit': 18,
            },
        },
        {
            'url': 'https://sexbjcam.com/2026/09/14/kbj26091416_eunyoung1238_20260805/',
            'skip': 'playrecord.biz vidhide CDNs send no bytes',
            'md5': '3828920b0c4b971f47d194b13ac4033b',
            'info_dict': {
                'id': 'kbj26091416_eunyoung1238_20260805',
                'ext': 'mp4',
                'title': 'kbj26091416_eunyoung1238_20260805',
                'description': 'kbj26091416_eunyoung1238_20260805',
                'thumbnail': r're:https?://sexbjcam\.com/wp-content/uploads/.+\.jpg',
                'duration': 402,
                'timestamp': 1789344306,
                'upload_date': '20260914',
                'cast': ['eunyoung1238'],
                'categories': ['KOREAN BJ'],
                'tags': ['sooplive'],
                'age_limit': 18,
            },
        },
        {
            'url': 'https://sexbjcam.com/2026/08/26/kbj26082661_pandaclass_20260820/',
            'md5': '2e8b79c233b3a6ff2530429974f0cb63',
            'info_dict': {
                'id': 'kbj26082661_pandaclass_20260820',
                'ext': 'mp4',
                'title': 'kbj26082661_pandaclass_20260820',
                'description': 'kbj26082661_pandaclass_20260820',
                'thumbnail': r're:https?://sexbjcam\.com/wp-content/uploads/.+\.jpg',
                'duration': 2141,
                'timestamp': 1787705416,
                'upload_date': '20260826',
                'cast': ['pandaclass'],
                'categories': ['KOREAN BJ'],
                'tags': ['PandaTV'],
                'age_limit': 18,
            },
            'skip': 'video gone',
        },
        {
            'url': 'https://sexbjcam.com/2025/12/16/kbj25121646_loveu22_20250830/',
            'only_matching': True,
        },
        {
            'url': 'https://www.sexbjcam.com/2025/12/16/kbj25121646_loveu22_20250830',
            'only_matching': True,
        },
    ]

    # FileSunny player AES-128 key/IV prefix (codepoints of keyChars/saltChars in the SPA)
    _FILESUNNY_KEY = bytes.fromhex('1d54a1d53c1d56e1d6811d53c1d6831d')
    _FILESUNNY_IV_PREFIX = '1f5101f5dd1f5111f6aa1f6e126a1'

    def _filesunny_iv(self, extra=''):
        iv_hex = f'{self._FILESUNNY_IV_PREFIX}{extra.encode().hex()}'
        return bytes.fromhex(iv_hex[:32].ljust(32, '0'))

    def _filesunny_encrypt(self, plaintext, extra):
        return aes_cbc_encrypt_bytes(
            plaintext.encode(), self._FILESUNNY_KEY, self._filesunny_iv(extra)).hex()

    def _filesunny_decrypt(self, ciphertext_hex, extra):
        ciphertext_hex = re.sub(r'\s+', '', ciphertext_hex)
        return unpad_pkcs7(aes_cbc_decrypt_bytes(
            bytes.fromhex(ciphertext_hex), self._FILESUNNY_KEY, self._filesunny_iv(extra))).decode()

    def _extract_embed_url(self, webpage, page_url):
        embed_url = url_or_none(self._html_search_meta('embedUrl', webpage, default=None))
        if embed_url:
            return embed_url

        player_html = self._search_regex(
            r'<div[^>]+class=["\']responsive-player["\'][^>]*>(.*?)</div>',
            webpage,
            'player',
            default='',
            flags=re.DOTALL | re.I,
        )
        for iframe in re.finditer(r'<iframe\b[^>]*>', player_html, re.I):
            src = url_or_none(unescapeHTML(extract_attributes(iframe.group(0)).get('src')))
            if src:
                return urljoin(page_url, src)
        return None

    def _extract_filesunny_formats(self, player_url, video_id):
        parsed = urllib.parse.urlparse(player_url)
        host = parsed.hostname
        slug = parsed.path.rstrip('/').rsplit('/', 1)[-1]
        if not host or not slug:
            return [], {}, None, None

        headers = {
            'Referer': player_url,
            'Origin': f'{parsed.scheme}://{host}',
            'Accept': 'application/json, text/plain, */*',
        }
        token = self._filesunny_encrypt(slug, host)
        urlh = self._request_webpage(
            f'{parsed.scheme}://{host}/api/stream/tracking?c={token}&transport=body',
            video_id, 'Downloading FileSunny stream', headers=headers,
            impersonate=True, expected_status=(200, 204))
        tracking = urlh.headers.get('X-Tracking')
        if not tracking:
            return [], {}, None, None

        stream = traverse_obj(
            self._parse_json(self._filesunny_decrypt(tracking, host), video_id),
            ('stream', {dict})) or {}
        headers = {'Referer': player_url}
        formats, subtitles = [], {}
        for key in ('hls', 'tiktok', 'tiktok_alt', 'direct'):
            media_url = url_or_none(stream.get(key))
            if not media_url:
                continue
            try:
                m3u8_doc = self._download_webpage(
                    media_url, video_id, 'Downloading m3u8 information',
                    headers=headers, impersonate=True)
            except ExtractorError:
                continue
            if not m3u8_doc or not m3u8_doc.lstrip().startswith('#EXTM3U'):
                continue
            hls_fmts, hls_subs = self._parse_m3u8_formats_and_subtitles(
                m3u8_doc, media_url, ext='mp4', entry_protocol='m3u8', m3u8_id='hls',
                video_id=video_id, headers=headers)
            for f in hls_fmts:
                f.setdefault('http_headers', headers)
                f.setdefault('impersonate', True)
            formats.extend(hls_fmts)
            self._merge_subtitles(hls_subs, target=subtitles)
            if formats:
                break
        return formats, subtitles, None, url_or_none(stream.get('poster'))

    def _extract_player_formats(self, embed_url, video_id):
        headers = {'Referer': embed_url}
        webpage, urlh = self._download_webpage_handle(
            embed_url, video_id, 'Downloading embed player', headers=headers, impersonate=True,
        )
        player_url = urlh.url

        if 'File is no longer available' in webpage:
            raise ExtractorError('Video expired or has been deleted', expected=True)

        host = urllib.parse.urlparse(player_url).hostname or ''
        if 'filesunny' in host or 'id="sf-boot"' in webpage or 'FileSunny' in webpage:
            formats, subtitles, duration, thumbnail = self._extract_filesunny_formats(
                player_url, video_id)
            if formats:
                return formats, subtitles, duration, thumbnail

        packed = self._search_regex(r'(eval\(function\(p,a,c,k,e,d\).+)', webpage, 'packed player', default=None)
        decoded = decode_packed_codes(packed) if packed else webpage
        links = self._search_json(r'var\s+links\s*=', decoded, 'player links', video_id, default={})
        headers = {'Referer': player_url}

        candidates, seen = [], set()
        for key in ('hls2', 'hls4', 'hls3'):
            media_url = url_or_none(urljoin(player_url, links.get(key)))
            if media_url and media_url not in seen:
                seen.add(media_url)
                candidates.append(media_url)
        for media_url in re.findall(r'https?://[^\'"\\\s<>]+', decoded):
            media_url = url_or_none(unescapeHTML(media_url.rstrip('\\,;')))
            if not media_url or media_url in seen:
                continue
            ext = determine_ext(media_url)
            if ext in ('m3u8', 'mp4') or '.m3u8' in media_url:
                seen.add(media_url)
                candidates.append(media_url)

        if any('.m3u8' in media_url for media_url in candidates):
            candidates = [u for u in candidates if '.m3u8' in u or determine_ext(u) == 'mp4']

        formats, subtitles = [], {}
        for media_url in candidates:
            ext = determine_ext(media_url)
            if ext == 'mp4' and '.m3u8' not in media_url:
                formats.append(
                    {
                        'url': media_url,
                        'ext': 'mp4',
                        'http_headers': headers,
                        'impersonate': True,
                    },
                )
                continue
            # One mirror often times out. A warning here aborts the download
            # tests before a later mirror is tried, so swallow and continue.
            try:
                m3u8_doc = self._download_webpage(
                    media_url, video_id, 'Downloading m3u8 information',
                    headers=headers, impersonate=True,
                )
            except ExtractorError:
                continue
            if not m3u8_doc or not m3u8_doc.lstrip().startswith('#EXTM3U'):
                continue
            hls_fmts, hls_subs = self._parse_m3u8_formats_and_subtitles(
                m3u8_doc, media_url, ext='mp4', m3u8_id='hls', video_id=video_id, headers=headers,
            )
            for f in hls_fmts:
                f.setdefault('http_headers', headers)
                f.setdefault('impersonate', True)
            formats.extend(hls_fmts)
            self._merge_subtitles(hls_subs, target=subtitles)
            if formats:
                break

        duration = parse_duration(
            self._search_regex(r'\bduration\s*:\s*["\']([^"\']+)["\']', decoded, 'duration', default=None),
        )
        thumbnail = url_or_none(
            self._search_regex(r'\bimage\s*:\s*["\']([^"\']+)["\']', decoded, 'thumbnail', default=None),
        )
        return formats, subtitles, duration, thumbnail

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id, impersonate=True)

        embed_url = self._extract_embed_url(webpage, url)
        if not embed_url:
            raise ExtractorError('No player embed found', expected=True)

        formats, subtitles, duration, thumbnail = self._extract_player_formats(embed_url, video_id)
        if not formats:
            self.raise_no_formats('No video formats found', expected=True, video_id=video_id)

        return {
            'id': video_id,
            'title': (
                self._html_search_regex(
                    r'<h1[^>]+class=["\']entry-title["\'][^>]*>([^<]+)', webpage, 'title', default=None,
                )
                or self._og_search_title(webpage, default=None)
                or video_id
            ),
            'description': (
                self._og_search_description(webpage, default=None)
                or self._html_search_meta('description', webpage, default=None)
            ),
            'thumbnail': (
                url_or_none(self._html_search_meta('thumbnailUrl', webpage, default=None))
                or self._og_search_thumbnail(webpage, default=None)
                or thumbnail
            ),
            'duration': parse_duration(self._html_search_meta('duration', webpage, default=None)) or duration,
            'timestamp': parse_iso8601(self._html_search_meta('uploadDate', webpage, default=None)),
            'cast': orderedSet(re.findall(r'https?://(?:www\.)?sexbjcam\.com/actor/[^"\']+"[^>]*>([^<]+)', webpage))
            or None,
            'categories': orderedSet(
                re.findall(r'https?://(?:www\.)?sexbjcam\.com/category/[^"\']+"[^>]*title=["\']([^"\']+)', webpage),
            )
            or None,
            'tags': orderedSet(
                re.findall(r'https?://(?:www\.)?sexbjcam\.com/tag/[^"\']+"[^>]*title=["\']([^"\']+)', webpage),
            )
            or None,
            'age_limit': 18,
            'formats': formats,
            'subtitles': subtitles,
            'http_headers': {'Referer': embed_url},
            'impersonate': True,
        }
