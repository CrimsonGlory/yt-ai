import json
import urllib.parse

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    determine_ext,
    merge_dicts,
    orderedSet,
    url_or_none,
)
from ..utils.traversal import traverse_obj


class AZMedienIE(InfoExtractor):
    IE_DESC = 'AZ Medien videos'
    _VALID_URL = r'''(?x)
                    https?://
                        (?:www\.|tv\.)?
                        (?:
                            telezueri\.ch|
                            telebaern\.tv|
                            telem1\.ch|
                            tvo-online\.ch
                        )/
                        (?:
                            sendungen/[^/?#]+/play/(?P<id>\d+)
                            |[^/?#]+/(?P<legacy_id>[^/?#]+-\d+)
                        )
                    '''

    _TESTS = [{
        'url': 'https://tv.telezueri.ch/sonntalk/bundesrats-vakanzen-eu-rahmenabkommen-133214569',
        'info_dict': {
            'id': '190131688',
            'ext': 'mp4',
            'title': 'Bundesrats-Vakanzen / EU-Rahmenabkommen',
            'description': 'md5:dd9f96751ec9c35e409a698a328402f3',
            'thumbnail': r're:https://files\.oneplus\.ch/.+',
            'duration': 1920,
            'timestamp': 1538324400,
            'upload_date': '20180930',
        },
    }, {
        'url': 'https://www.telezueri.ch/sendungen/sonntalk/play/190131688',
        'only_matching': True,
    }, {
        'url': 'https://www.telem1.ch/sendungen/aktuell/play/182934222',
        'only_matching': True,
    }, {
        'url': 'https://www.telebaern.tv/telebaern-news/montag-1-oktober-2018-ganze-sendung-133531189#video=0_7xjo9lf1',
        'only_matching': True,
    }]
    _API_BASE = 'https://api.oneplus.ch'

    def _real_extract(self, url):
        mobj = self._match_valid_url(url)
        video_id = mobj.group('id') or mobj.group('legacy_id')
        webpage, urlh = self._download_webpage_handle(url, video_id)

        playback_id = self._search_regex(
            r'''playbackId:\s*['"](?P<id>[al]_\d+)['"]''',
            webpage, 'playback id')
        video_id = playback_id.partition('_')[2] or video_id
        query_hash = self._search_regex(
            r'"RegioTvPlaybackContext"\s*:\s*"(?P<hash>[0-9a-f]{64})"',
            webpage, 'query hash')

        parsed = urllib.parse.urlparse(urlh.url)
        origin = f'{parsed.scheme}://{parsed.netloc}'
        data = self._download_json(
            f'{self._API_BASE}/api/pgql', video_id,
            query={
                'id': query_hash,
                'operationName': 'RegioTvPlaybackContext',
                'variables': json.dumps({'playbackId': playback_id}, separators=(',', ':')),
            },
            headers={
                'Accept': 'application/json',
                'Origin': origin,
                'Referer': urlh.url,
            })

        errors = traverse_obj(data, ('errors', ..., {dict})) or []
        if any(traverse_obj(e, ('extensions', 'code', {str})) == 'OP_GEO_BLOCKED' for e in errors):
            self.raise_geo_restricted(countries=['CH'])
        if errors:
            message = ', '.join(orderedSet(traverse_obj(errors, (..., 'message', {str}))))
            raise ExtractorError(message or 'OnePlus GraphQL error', expected=True)

        media_urls = orderedSet(traverse_obj(data, (
            'data', 'playbackContext', 'licenses', ..., 'videoUrl', {url_or_none})))
        if not media_urls:
            self.raise_no_formats('No playback URL', expected=True, video_id=video_id)

        formats, subtitles = [], {}
        is_live = playback_id.startswith('l_')
        for media_url in media_urls:
            ext = determine_ext(media_url)
            if ext == 'm3u8':
                fmts, subs = self._extract_m3u8_formats_and_subtitles(
                    media_url, video_id, 'mp4', m3u8_id='hls', fatal=False, live=is_live)
                formats.extend(fmts)
                self._merge_subtitles(subs, target=subtitles)
            elif ext == 'mpd':
                fmts, subs = self._extract_mpd_formats_and_subtitles(
                    media_url, video_id, mpd_id='dash', fatal=False)
                formats.extend(fmts)
                self._merge_subtitles(subs, target=subtitles)
            else:
                formats.append({'url': media_url, 'format_id': ext})

        json_ld = self._search_json_ld(
            webpage, video_id, expected_type='VideoObject', default={})
        json_ld.pop('url', None)

        return merge_dicts(json_ld, {
            'id': video_id,
            'title': (
                json_ld.get('title')
                or self._html_search_regex(
                    r'data-episode-title="([^"]+)"', webpage, 'title', default=None)
                or self._og_search_title(webpage, default=None)),
            'formats': formats,
            'subtitles': subtitles,
            'live_status': 'is_live' if is_live else None,
        })
