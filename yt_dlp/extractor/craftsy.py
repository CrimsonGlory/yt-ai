import json

from .brightcove import BrightcoveNewIE
from .common import InfoExtractor
from ..utils import (
    extract_attributes,
    get_element_html_by_class,
    get_element_text_and_html_by_tag,
    urljoin,
)
from ..utils.traversal import traverse_obj


class CraftsyIE(InfoExtractor):
    _VALID_URL = r'https?://www\.craftsy\.com/class/(?P<id>[\w-]+)'
    _TESTS = [{
        'url': 'https://www.craftsy.com/class/the-midnight-quilt-show-season-5/',
        'info_dict': {
            'id': 'the-midnight-quilt-show-season-5',
            'title': 'The Midnight Quilt Show Season 5',
            'description': 'md5:48a6712d05a56a1204597aa7956d7069',
        },
        'playlist_count': 10,
    }, {
        'url': 'https://www.craftsy.com/class/sew-your-own-designer-handbag/',
        'info_dict': {
            'id': 'sew-your-own-designer-handbag',
            'title': 'Sew Your Own Designer Handbag',
            'description': 'md5:628f4d44b03e61b6291eceb9e939aaad',
        },
        'playlist_mincount': 1,
        'expected_warnings': ['Only extracting preview'],
    }, {
        'url': 'https://www.craftsy.com/class/all-access-estes-park-wool-market/',
        'info_dict': {
            'id': 'all-access-estes-park-wool-market',
            'title': 'All Access: Estes Park Wool Market',
            'description': 'md5:2e1355c2fee3899f4219836b00fe7775',
        },
        'playlist_count': 6,
    }]

    def _call_livewire(self, url, webpage, snapshot, method, params, video_id, note):
        csrf = self._search_regex(
            r'\bdata-csrf=["\']([^"\']+)', webpage, 'csrf token', default=None)
        update_uri = self._search_regex(
            r'\bdata-update-uri=["\']([^"\']+)', webpage, 'livewire update uri', default=None)
        if not csrf or not update_uri or not snapshot:
            return None
        return self._download_json(
            urljoin(url, update_uri), video_id, note, fatal=False,
            data=json.dumps({
                '_token': csrf,
                'components': [{
                    'snapshot': snapshot,
                    'updates': {},
                    'calls': [{'path': '', 'method': method, 'params': params}],
                }],
            }).encode(),
            headers={
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'X-Livewire': '',
                'X-CSRF-TOKEN': csrf,
                'Origin': 'https://www.craftsy.com',
                'Referer': url,
            })

    def _resolve_lessons_via_livewire(self, url, webpage, snapshot, lessons, video_id):
        resolved = []
        for idx, lesson in enumerate(lessons, start=1):
            data = self._call_livewire(
                url, webpage, snapshot, 'setLesson', [idx], video_id,
                f'Downloading lesson {idx} player')
            html = traverse_obj(data, ('components', 0, 'effects', 'html', {str})) or ''
            bc_id = self._search_regex(
                r'<video-js\b[^>]+\bdata-video-id=["\'](\d+)', html, 'video id', default=None)
            if not bc_id:
                continue
            resolved.append({
                'video_id': bc_id,
                'title': lesson.get('title'),
            })
        return resolved

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)

        video_player = get_element_html_by_class('class-video-player', webpage)
        player_attrs = extract_attributes(video_player or '')
        video_data = traverse_obj(player_attrs, (
            'wire:snapshot', {json.loads}, 'data', {dict})) or {}
        video_js = traverse_obj(video_player, (
            {lambda x: get_element_text_and_html_by_tag('video-js', x)}, 1, {extract_attributes})) or {}

        has_access = video_data.get('userHasAccess')
        lessons = list(traverse_obj(video_data, (
            'lessons', ..., ..., lambda _, v: v.get('video_id'))))

        if not lessons:
            lesson_meta = list(traverse_obj(video_data, (
                'lessons', ..., ..., lambda _, v: v.get('id') and v.get('has_video'))))
            if lesson_meta and has_access:
                lessons = self._resolve_lessons_via_livewire(
                    url, webpage, player_attrs.get('wire:snapshot'), lesson_meta, video_id)

        preview_id = video_js.get('data-video-id')
        if preview_id and preview_id not in traverse_obj(lessons, (..., 'video_id')):
            if not lessons and not has_access:
                self.report_warning(
                    'Only extracting preview. For the full class, pass cookies '
                    f'from an account that has access. {self._login_hint()}')
            lessons.append({'video_id': preview_id})

        if not lessons and not has_access:
            self.raise_login_required('You do not have access to this class')

        account_id = video_data.get('accountId') or video_js['data-account']
        player_id = video_data.get('playerId') or video_js.get('data-player') or 'default'

        def entries(lessons):
            for lesson in lessons:
                yield self.url_result(
                    f'http://players.brightcove.net/{account_id}/{player_id}_default/index.html?videoId={lesson["video_id"]}',
                    BrightcoveNewIE, lesson['video_id'], lesson.get('title'))

        return self.playlist_result(
            entries(lessons), video_id, self._html_search_meta(('og:title', 'twitter:title'), webpage),
            self._html_search_meta(('og:description', 'description'), webpage, default=None))
