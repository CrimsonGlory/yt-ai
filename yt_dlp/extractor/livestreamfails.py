from .common import InfoExtractor
from ..utils import traverse_obj, unified_timestamp, url_or_none


class LivestreamfailsIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?livestreamfails\.com/(?:clip|post)/(?P<id>[^/?#]+)'
    _TESTS = [{
        'url': 'https://livestreamfails.com/clip/139200',
        'md5': '8a03aea1a46e94a05af6410337463102',
        'info_dict': {
            'id': '139200',
            'ext': 'mp4',
            'title': 'Streamer jumps off a trampoline at full speed',
            'creator': 'paradeev1ch',
            'thumbnail': r're:^https?://.+',
            'timestamp': 1656271785,
            'upload_date': '20220626',
            'creators': list,
        },
    }, {
        'url': 'https://livestreamfails.com/clip/wFthXlzklR8m/streamer-jumps-off-a-trampoline-at-full-speed',
        'only_matching': True,
    }, {
        'url': 'https://livestreamfails.com/post/139200',
        'only_matching': True,
    }]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        video_obj = next((
            ld for ld in self._yield_json_ld(webpage, video_id, fatal=False)
            if ld.get('@type') == 'VideoObject'), {})
        video_url = url_or_none(video_obj.get('contentUrl')) or self._og_search_video_url(webpage)
        if not video_url:
            self.raise_no_formats('Unable to extract clip video URL', expected=True, video_id=video_id)

        thumbnail = traverse_obj(
            video_obj, ('thumbnailUrl', ..., {url_or_none}, any),
        ) or self._og_search_thumbnail(webpage)

        return {
            'id': video_id,
            'url': video_url,
            'title': video_obj.get('name') or self._og_search_title(webpage),
            'creator': traverse_obj(video_obj, ('creator', 'name', {str})),
            'thumbnail': thumbnail,
            'timestamp': unified_timestamp(video_obj.get('uploadDate')),
        }
