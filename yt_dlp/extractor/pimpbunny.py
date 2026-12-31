import re

from .common import InfoExtractor
from ..utils import (
    extract_attributes,
    int_or_none,
    merge_dicts,
    parse_count,
    parse_resolution,
    str_or_none,
    traverse_obj,
    unescapeHTML,
    unified_timestamp,
    url_or_none,
    urljoin,
)


class PimpBunnyIE(InfoExtractor):
    IE_DESC = 'pimpbunny.com'
    _VALID_URL = r'https?://(?:www\.)?pimpbunny\.com/(?:[a-z]{2}/)?(?:videos|embed)/(?P<id>[^/?#]+)'
    _TESTS = [{
        'url': 'https://pimpbunny.com/videos/outdoor-teasing-with-helayna-marie/',
        'md5': '1569d5fa269066564d7d45088b2ed4f4',
        'info_dict': {
            'id': '467113',
            'ext': 'mp4',
            'title': 'Outdoor Teasing With Helayna Marie',
            'description': str,
            'thumbnail': r're:https?://pimpbunny\.com/contents/videos_screenshots/.+\.jpg',
            'timestamp': 1762819200,
            'upload_date': '20251111',
            'view_count': int,
            'like_count': int,
            'duration': 532,
            'age_limit': 18,
            'tags': 'count:20',
            'cast': ['Helayna Marie'],
        },
    }, {
        'url': 'https://pimpbunny.com/embed/467113',
        'only_matching': True,
    }, {
        'url': 'https://pimpbunny.com/es/videos/outdoor-teasing-with-helayna-marie/',
        'only_matching': True,
    }]

    def _decode_astro(self, obj):
        if isinstance(obj, list) and len(obj) >= 2 and obj[0] in (0, 1):
            payload = obj[1]
            if obj[0] == 0:
                return self._decode_astro(payload)
            return [self._decode_astro(item) for item in payload]
        if isinstance(obj, dict):
            return {key: self._decode_astro(value) for key, value in obj.items()}
        return obj

    def _astro_island_props(self, webpage, name, video_id):
        island = self._search_regex(
            rf'(<astro-island[^>]+(?:component-url|component-export)="[^"]*{re.escape(name)}[^"]*"[^>]*>)',
            webpage, f'{name} island', default='')
        if not island:
            return {}
        props = extract_attributes(island).get('props')
        if not props:
            return {}
        return self._decode_astro(
            self._parse_json(unescapeHTML(props), video_id, fatal=False) or {})

    def _real_extract(self, url):
        display_id = self._match_id(url)
        webpage = self._download_webpage(url, display_id, impersonate=True)

        player = self._astro_island_props(webpage, 'OpenPlayer', display_id)
        formats = []
        for src in traverse_obj(player, ('sources', lambda _, v: url_or_none(v['src']))):
            video_url = src['src']
            format_id = str_or_none(src.get('name'))
            formats.append({
                'url': video_url,
                'format_id': format_id,
                'ext': 'mp4',
                **(parse_resolution(format_id) or parse_resolution(video_url) or {}),
                'http_headers': {'Referer': url},
                'impersonate': True,
            })
        if not formats:
            for video_url in re.findall(
                    r'https?://(?:www\.)?pimpbunny\.com/get_video/[^"&]+', unescapeHTML(webpage)):
                if re.search(r'_(?:pb_)?preview\.mp4', video_url):
                    continue
                formats.append({
                    'url': video_url,
                    'ext': 'mp4',
                    **(parse_resolution(video_url) or {}),
                    'http_headers': {'Referer': url},
                    'impersonate': True,
                })
        self._remove_duplicate_formats(formats)

        info = self._search_json_ld(
            webpage, display_id, expected_type='VideoObject', default={})
        info.pop('url', None)
        info.pop('ext', None)

        rating = self._astro_island_props(webpage, 'RatingBar', display_id)
        title = (
            self._html_search_regex(
                r'id="video-title"[^>]*>([^<]+)', webpage, 'title', default=None)
            or info.get('title')
            or self._og_search_title(webpage, default=None)
            or self._html_extract_title(webpage))
        if title:
            title = re.sub(r'\s*\|\s*PimpBunny\s*$', '', title).strip() or title

        tags = re.findall(r'<meta\s+property="video:tag"\s+content="([^"]+)"', webpage)
        thumbnail = (
            url_or_none(self._og_search_thumbnail(webpage, default=None))
            or urljoin(url, traverse_obj(player, ('thumbnails', 'url', {url_or_none}))))
        video_id = str_or_none(player.get('videoId')) or display_id

        return merge_dicts(info, {
            'id': video_id,
            'title': title,
            'description': info.get('description') or self._og_search_description(webpage),
            'thumbnail': thumbnail,
            'timestamp': unified_timestamp(self._html_search_meta(
                'video:release_date', webpage, default=None)),
            'view_count': parse_count(self._search_regex(
                r'class="_views_[^"]*">(?:<svg[^>]*>.*?</svg>\s*)?([^<]+)',
                webpage, 'view count', default=None, flags=re.S)),
            'like_count': int_or_none(rating.get('likes')),
            'formats': formats,
            'age_limit': 18,
            'tags': tags or None,
            'cast': list(dict.fromkeys(re.findall(
                r'<a[^>]+href="/onlyfans-creators/[^"]+"[^>]*>\s*([^<]+?)\s*</a>', webpage))) or None,
        })
