import re

from .common import InfoExtractor
from ..utils import (
    clean_html,
    extract_attributes,
    get_element_by_class,
    get_element_html_by_class,
    get_elements_by_class,
    int_or_none,
    parse_count,
    parse_duration,
    unescapeHTML,
)
from ..utils.traversal import traverse_obj


class Rule34VideoIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?rule34video\.com/videos?/(?P<id>\d+)'
    _TESTS = [
        {
            'url': 'https://rule34video.com/video/3065157/shot-it-mmd-hmv/',
            'skip': 'rule34video.com HTTP 503 from this environment',
            'md5': 'ffccac2c23799dabbd192621ae4d04f3',
            'info_dict': {
                'id': '3065157',
                'ext': 'mp4',
                'title': 'Shot It-(mmd hmv)',
                'thumbnail': 'https://rule34video.com/contents/videos_screenshots/3065000/3065157/preview.jpg',
                'age_limit': 18,
                'comment_count': int,
                'timestamp': 1639872000,
                'description': 'https://discord.gg/aBqPrHSHvv',
                'upload_date': '20211219',
                'tags': 'mincount:10',
            },
        },
        {
            'url': 'https://rule34video.com/videos/3065296/lara-in-trouble-ep-7-wildeerstudio/',
            'md5': '6bb5169f9f6b38cd70882bf2e64f6b86',
            'info_dict': {
                'id': '3065296',
                'ext': 'mp4',
                'title': 'Lara in Trouble Ep. 7 [WildeerStudio]',
                'thumbnail': 'https://rule34video.com/contents/videos_screenshots/3065000/3065296/preview.jpg',
                'age_limit': 18,
                'comment_count': int,
                'timestamp': 1640189400,
                'description': 'Lara in Trouble Ep. 7 [WildeerStudio]',
                'upload_date': '20211222',
                'tags': 'mincount:40',
            },
            'skip': 'rule34video.com HTTP 503 from this environment',
        },
    ]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        # /videos/{id}/slug 301s to http://.../video/{id}/slug; DDoS-Guard 502s that HTTP hop.
        webpage_url = re.sub(
            r'(?i)^https?://(?:www\.)?rule34video\.com/videos?/',
            'https://rule34video.com/video/', url, count=1)
        webpage = self._download_webpage(webpage_url, video_id)

        formats = []

        for mobj in re.finditer(
                r'<a[^>]+href="(?P<video_url>[^"]+download=true[^"]+)"[^>]*>'
                r'(?:(?!</a>).)*?(?P<ext>MP4|WEBM|FLV)\s+(?P<quality>\d+)p',
                webpage, re.I | re.S):
            formats.append({
                'url': unescapeHTML(mobj.group('video_url')),
                'ext': mobj.group('ext').lower(),
                'height': int_or_none(mobj.group('quality')),
                'format_id': f'{mobj.group("quality")}p',
            })

        categories, creators, uploader, uploader_url = [None] * 4
        for col in get_elements_by_class('col', webpage):
            label = clean_html(get_element_by_class('label', col))
            if label == 'Categories:':
                categories = list(map(clean_html, get_elements_by_class('item', col)))
            elif label == 'Artist:':
                creators = list(map(clean_html, get_elements_by_class('item', col)))
            elif label == 'Uploaded By:':
                uploader = clean_html(get_element_by_class('name', col))
                uploader_url = extract_attributes(get_element_html_by_class('name', col) or '').get('href')

        return {
            **traverse_obj(self._search_json_ld(webpage, video_id, default={}), ({
                'title': 'title',
                'view_count': 'view_count',
                'like_count': 'like_count',
                'duration': 'duration',
                'timestamp': 'timestamp',
                'description': 'description',
                'thumbnail': ('thumbnails', 0, 'url'),
            })),
            'id': video_id,
            'formats': formats,
            'title': self._html_extract_title(webpage),
            'thumbnail': self._html_search_regex(
                r'preview_url:\s+\'([^\']+)\'', webpage, 'thumbnail', default=None),
            'duration': parse_duration(self._html_search_regex(
                r'"icon-clock"></i>\s+<span>((?:\d+:?)+)', webpage, 'duration', default=None)),
            'view_count': int_or_none(self._html_search_regex(
                r'"icon-eye"></i>\s+<span>([ \d]+)', webpage, 'views', default='').replace(' ', '')),
            'like_count': parse_count(get_element_by_class('voters count', webpage)),
            'comment_count': int_or_none(self._search_regex(
                (r'Comments\s*<small>([\d,]+)</small>',
                 r'href="#tab_comments"[^>]*>[\s\S]*?vp-count"[^>]*>\s*([\d,]+)',
                 r'[^(]+\((\d+)\)'),
                webpage, 'comment count', default=None)),
            'age_limit': 18,
            'creators': creators,
            'uploader': uploader,
            'uploader_url': uploader_url,
            'categories': categories,
            'tags': list(map(unescapeHTML, re.findall(
                r'<a class="tag_item"[^>]+\bhref="https://rule34video\.com/tags/[^"]+"[^>]*>(?P<tag>[^>]*)</a>', webpage))),
        }
