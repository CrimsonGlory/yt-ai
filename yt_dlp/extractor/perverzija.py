import hashlib
import json
import re
import urllib.parse

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    int_or_none,
    merge_dicts,
    orderedSet,
    strip_or_none,
    url_or_none,
    urljoin,
)


class PerverzijaIE(InfoExtractor):
    IE_DESC = 'Perverzija'
    _VALID_URL = (
        r'https?://(?:www\.)?tube\.perverzija\.com/'
        r'(?!(?:studio(?:s)?|stars?|tags?|featured-scenes|vr|full-movie|'
        r'page|search|author|feed|comments|your-favourite-videos|'
        r'wp-(?:json|content|admin|includes))(?:/|$|[?#]))'
        r'(?P<id>[^/?#]+)/?(?:[?#]|$)'
    )
    _XTREME_RE = (
        r'https?://(?P<host>[\w.-]+\.xtremestream\.(?:xyz|co|cc))/'
        r'player/index\.php\?data=(?P<data>[0-9a-fA-F]+)'
    )
    _TESTS = [
        {
            'url': 'https://tube.perverzija.com/fakehuboriginals-tru-kait-the-fertility-clinic/',
            'md5': '5d226e4827c6963ba86c01afd3d934a2',
            'info_dict': {
                'id': 'fakehuboriginals-tru-kait-the-fertility-clinic',
                'ext': 'mp4',
                'title': 'FakeHubOriginals – Tru Kait – The Fertility Clinic',
                'description': 'md5:53165f2376f6845a350a36d7d115b408',
                'thumbnail': r're:https://tube\.perverzija\.com/wp-content/uploads/.+\.(?:jpe?g|png)',
                'duration': 1451,
                'timestamp': 1659733316,
                'upload_date': '20220805',
                'uploader': 'Perverzija.com',
                'age_limit': 18,
            },
            'params': {'fixup': 'never'},
        },
        {
            'url': 'https://www.tube.perverzija.com/fakehuboriginals-tru-kait-the-fertility-clinic/',
            'only_matching': True,
        },
        {
            'url': 'https://tube.perverzija.com/missax-liz-jordan-shes-downstairs/',
            'only_matching': True,
        },
    ]

    def _download_xtremestream_bytes(self, api, video_id, note, query, headers):
        urlh = self._request_webpage(
            api, video_id, note, query=query, headers=headers, fatal=False, errnote=False,
            impersonate=True)
        if urlh is False:
            return None
        return urlh.read()

    def _extract_xtremestream_ftk(self, host, data, player, player_url, video_id):
        vt = self._search_regex(
            r'XSFTK\.boot\s*\(\s*["\'][0-9a-fA-F]+["\']\s*,\s*["\']([^"\']+)["\']',
            player, 'xtremestream token', default=None)
        if not vt:
            return [], {}
        api = f'https://{host}/player/proto_api.php'
        headers = {
            'Referer': player_url,
            'Origin': f'https://{host}',
            'X-XS-P': '1',
        }
        query = {'data': data, 'vt': vt}
        key = self._download_xtremestream_bytes(
            api, video_id, 'Downloading XtremeStream AES key',
            {**query, 'op': 'key'}, headers)
        manifest_blob = self._download_xtremestream_bytes(
            api, video_id, 'Downloading XtremeStream manifest',
            {**query, 'op': 'manifest'}, headers)
        if not key or len(key) not in (16, 24, 32) or not manifest_blob:
            return [], {}

        digest = hashlib.sha256(f'M|{data}|{vt}'.encode()).digest()
        try:
            manifest = json.loads(bytes(
                b ^ digest[i % len(digest)] for i, b in enumerate(manifest_blob)))
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError):
            return [], {}
        if not isinstance(manifest, dict):
            return [], {}

        cdns = [c for c in (manifest.get('cdn') or []) if isinstance(c, str) and c]
        if not cdns:
            return [], {}

        http_headers = {
            'Referer': player_url,
            'Origin': f'https://{host}',
        }
        key_uri = f'{api}?{urllib.parse.urlencode({**query, "op": "key"})}'
        formats = []
        for quality, meta in manifest.items():
            if not re.fullmatch(r'\d+p?', str(quality)) or not isinstance(meta, dict):
                continue
            durs = meta.get('durs') or []
            if not durs:
                continue
            q = str(quality)
            lines = [
                '#EXTM3U',
                '#EXT-X-VERSION:3',
                f'#EXT-X-TARGETDURATION:{int_or_none(meta.get("td")) or 10}',
                '#EXT-X-MEDIA-SEQUENCE:0',
                '#EXT-X-PLAYLIST-TYPE:VOD',
                f'#EXT-X-KEY:METHOD=AES-128,URI="{key_uri}"',
            ]
            for i, dur in enumerate(durs):
                cdn = cdns[i % len(cdns)]
                lines.append(f'#EXTINF:{dur},')
                lines.append(f'https://{cdn}/cdn/down/{data}/{q}_enc/{q}{i}.html')
            lines.append('#EXT-X-ENDLIST')
            res = str(meta.get('res') or '').split('x')
            formats.append({
                'format_id': f'ftk-{q}',
                'ext': 'mp4',
                'protocol': 'm3u8_native',
                'url': lines[7],
                'hls_media_playlist_data': '\n'.join(lines) + '\n',
                'hls_aes': {'key': key.hex()},
                'http_headers': http_headers,
                'impersonate': True,
                'width': int_or_none(res[0]) if len(res) == 2 else None,
                'height': int_or_none(res[1]) if len(res) == 2 else int_or_none(q),
                'tbr': int_or_none(meta.get('bw'), scale=1000),
            })
        return formats, {}

    def _extract_xtremestream(self, webpage, video_id, referer):
        matches = list(re.finditer(self._XTREME_RE, webpage))
        if not matches:
            return [], {}

        data = matches[0].group('data')
        hosts = orderedSet(m.group('host') for m in matches)
        xs_host = self._search_regex(
            r'data-xtremestream=(["\'])(?P<host>[^"\']+)\1', webpage, 'xtremestream host', default=None, group='host',
        )
        if xs_host:
            hosts.append(xs_host if '.' in xs_host else f'{xs_host}.xtremestream.xyz')

        for host in hosts:
            player_url = f'https://{host}/player/index.php?data={data}'
            player = self._download_webpage(
                player_url,
                video_id,
                note=f'Downloading XtremeStream player ({host})',
                errnote=False,
                fatal=False,
                headers={'Referer': referer},
                impersonate=True,
            )
            if not player:
                continue
            formats, subtitles = self._extract_xtremestream_ftk(
                host, data, player, player_url, video_id)
            if formats:
                return formats, subtitles
            loader = self._search_regex(r'm3u8_loader_url\s*=\s*`([^`]+)`', player, 'm3u8 loader', default=None)
            xs_id = self._search_regex(r'var\s+video_id\s*=\s*`([^`]+)`', player, 'xtremestream id', default=data)
            hls_candidates = []
            if loader:
                hls_candidates.append(urljoin(player_url, loader) + xs_id)
            hls_candidates.append(f'https://{host}/player/xs1.php?data={data}')
            headers = {'Referer': player_url}
            for hls_url in orderedSet(hls_candidates):
                formats, subtitles = self._extract_m3u8_formats_and_subtitles(
                    hls_url, video_id, 'mp4', m3u8_id='hls', headers=headers, fatal=False,
                )
                if formats:
                    for fmt in formats:
                        fmt.setdefault('http_headers', {}).update(headers)
                    return formats, subtitles
        return [], {}

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id, impersonate=True)
        formats, subtitles = self._extract_xtremestream(webpage, video_id, url)
        if not formats:
            raise ExtractorError('No video sources found', expected=True)

        json_ld = self._search_json_ld(webpage, video_id, expected_type='VideoObject', default={})
        json_ld.pop('url', None)
        json_ld.pop('ext', None)

        title = strip_or_none(
            self._html_search_regex(r'<h1[^>]*>([^<]+)', webpage, 'title', default=None),
        ) or self._og_search_title(webpage, default=None)
        if title:
            title = re.sub(r'^\s*Watch\s+', '', title)
            title = re.sub(r'\s*\|\s*Perverzija\.com\s*$', '', title).strip() or title

        return merge_dicts(
            json_ld,
            {
                'id': video_id,
                'title': title,
                'description': self._og_search_description(webpage, default=None),
                'thumbnail': url_or_none(self._og_search_thumbnail(webpage, default=None)),
                'age_limit': 18,
                'formats': formats,
                'subtitles': subtitles,
            },
        )
