import re

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    js_to_json,
    parse_count,
    parse_duration,
    parse_resolution,
    traverse_obj,
    unescapeHTML,
    url_or_none,
    urljoin,
)


class CamwhoresTVIE(InfoExtractor):
    IE_DESC = 'camwhores.tv'
    _VALID_URL = r'https?://(?:www\.)?camwhores\.tv/(?:videos|embed)/(?P<id>\d+)'
    _TESTS = [{
        'url': 'https://www.camwhores.tv/videos/12574/s-7ea3d536-bc75739a745523dd/',
        'md5': 'b476b3206c168150ea83c45c9136b6ff',
        'info_dict': {
            'id': '12574',
            'ext': 'mp4',
            'title': 'Sofitrolita private show 2015 May 07_08-03-54',
            'description': 'Sofitrolita playing for you in recorded private webcam online show 2015 May 07_08-03-54',
            'thumbnail': r're:https?://cdn\.camwhores\.tv/contents/videos_screenshots/.+\.jpg',
            'duration': 161,
            'view_count': int,
            'uploader': 'AdminSickPervert',
            'age_limit': 18,
            'categories': ['Chaturbate'],
            'tags': ['private show', 'Sofitrolita'],
            'cast': ['Sofitrolita'],
        },
    }, {
        'url': 'https://www.camwhores.tv/videos/5967342/sua-college-girls-massage-parlor/',
        'md5': 'c6f52cbd9c8e26f90f57cf7fcc98d84d',
        'info_dict': {
            'id': '5967342',
            'ext': 'mp4',
            'title': 'Sua - College Girls Massage Parlor',
            'description': 'https://www.youtube.com/channel/UCq3ddFGVFVZMCFTZptwZ8_g',
            'thumbnail': r're:https?://cdn\.camwhores\.tv/contents/videos_screenshots/.+\.jpg',
            'duration': 4005,
            'view_count': int,
            'uploader': 'Camwhores Queen',
            'age_limit': 18,
            'categories': ['Smotri', 'Naked'],
            'tags': ['sua', 'college', 'girls', 'massage', 'parlor'],
        },
    }, {
        'url': 'https://www.camwhores.tv/embed/12574',
        'only_matching': True,
    }, {
        'url': 'https://camwhores.tv/videos/12574/s-7ea3d536-bc75739a745523dd/',
        'only_matching': True,
    }]

    def _extract_kvs_flashvars(self, webpage, video_id):
        flashvars = self._search_json(
            r'var\s+flashvars\s*=', webpage, 'player config', video_id,
            transform_source=js_to_json, default={})
        if not flashvars.get('video_url'):
            flashvars = dict(re.findall(
                r'(video(?:_alt)?_url(?:\d*)?(?:_text)?|license_code|video_title|video_id|preview_url|video_categories|video_tags|video_models)\s*:\s*\'([^\']+)\'',
                webpage))
        return flashvars

    def _extract_kvs_formats(self, page_url, flashvars):
        from .generic import GenericIE

        formats = []
        for key in filter(re.compile(r'^video_(?:url|alt_url\d*)$').match, flashvars):
            video_url = flashvars[key]
            if not video_url or '/get_file/' not in video_url:
                continue
            format_id = flashvars.get(f'{key}_text', key)
            real_url = url_or_none(urljoin(page_url, GenericIE._kvs_get_real_url(
                video_url, flashvars.get('license_code'))))
            if not real_url:
                continue
            formats.append({
                'url': real_url,
                'format_id': format_id,
                'ext': 'mp4',
                **(parse_resolution(format_id) or parse_resolution(video_url) or {}),
                'http_headers': {'Referer': page_url},
            })
        return formats

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)

        if re.search(r'This video is a private video', webpage):
            self.raise_login_required('This video is private')
        if re.search(r'<h1>\s*Not Found\s*</h1>', webpage):
            raise ExtractorError('Video not found', expected=True)

        flashvars = self._extract_kvs_flashvars(webpage, video_id)
        formats = self._extract_kvs_formats(url, flashvars)

        if not formats:
            embed_url = url_or_none(urljoin(url, self._html_search_regex(
                (r'<div class="embed-wrap"[^>]*>\s*<iframe[^>]+src=["\']([^"\']+)["\']',
                 r'<iframe[^>]+src=["\']((?:https?:)?//(?:www\.)?camvideos\.org/embed/\d+[^"\']*)["\']'),
                webpage, 'embed URL', default=None)))
            if embed_url and 'camwhores.tv/embed/' not in embed_url:
                embed_webpage = self._download_webpage(
                    embed_url, video_id, note='Downloading embed webpage',
                    headers={'Referer': url})
                if 'You are not allowed to watch this video' in embed_webpage:
                    self.raise_login_required('This video is not available')
                formats = self._extract_kvs_formats(
                    embed_url, self._extract_kvs_flashvars(embed_webpage, video_id))

        if not formats:
            if re.search(r'videos? no longer available', webpage, re.IGNORECASE):
                raise ExtractorError('Video is no longer available', expected=True)
            raise ExtractorError('Unable to extract video URL')

        def split_csv(value):
            if not value:
                return None
            return [item.strip() for item in unescapeHTML(value).split(',') if item.strip()] or None

        def links(kind):
            items = [
                unescapeHTML(item) for item in re.findall(
                    rf'<a href="https?://[^"]+/{kind}/[^"]+"[^>]*>([^<]+)</a>', webpage)
                if item.strip()
            ]
            return items or None

        view_count_str = self._html_search_regex(
            r'Views:\s*<em[^>]*>([^<]+)</em>', webpage, 'view count', default=None)
        if view_count_str:
            view_count_str = view_count_str.replace(' ', '')

        title = (
            self._og_search_title(webpage, default=None)
            or self._html_search_regex(r'<h1>([^<]+)</h1>', webpage, 'title', default=None)
            or unescapeHTML(traverse_obj(flashvars, ('video_title', {str})))
            or self._html_extract_title(webpage))

        return {
            'id': video_id,
            'title': title,
            'description': (
                self._html_search_regex(
                    r'Description:\s*<em>(.*?)</em>', webpage, 'description',
                    default=None, flags=re.S)
                or self._html_search_meta('description', webpage)
                or self._og_search_description(webpage)),
            'thumbnail': self._og_search_thumbnail(webpage) or urljoin(
                url, traverse_obj(flashvars, ('preview_url', {url_or_none}))),
            'duration': parse_duration(self._html_search_regex(
                r'Duration:\s*<em[^>]*>([^<]+)</em>', webpage, 'duration', default=None)),
            'view_count': parse_count(view_count_str),
            'uploader': self._html_search_regex(
                r'<div class="username">\s*<a[^>]+>\s*([^<]+?)\s*</a>',
                webpage, 'uploader', default=None),
            'formats': formats,
            'age_limit': 18,
            'categories': links('categories') or split_csv(traverse_obj(flashvars, ('video_categories', {str}))),
            'tags': links('tags') or split_csv(traverse_obj(flashvars, ('video_tags', {str}))),
            'cast': links('models') or split_csv(traverse_obj(flashvars, ('video_models', {str}))),
        }
