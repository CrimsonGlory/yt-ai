from .common import InfoExtractor
from ..utils import (
    clean_html,
    determine_ext,
    extract_attributes,
    js_to_json,
    mimetype2ext,
    parse_duration,
    unescapeHTML,
    unified_strdate,
    url_or_none,
    urljoin,
)
from ..utils.traversal import find_element, traverse_obj


class TVNoeIE(InfoExtractor):
    IE_NAME = 'tvnoe'
    IE_DESC = 'Televize Noe'

    _VALID_URL = r'https?://(?:www\.)?tvnoe\.cz/porad/(?P<id>[\w-]+)'
    _TESTS = [{
        'url': 'https://www.tvnoe.cz/porad/43216-outdoor-films-s-mudr-tomasem-kempnym-pomahat-potrebnym-nejen-u-nas',
        'info_dict': {
            'id': '43216-outdoor-films-s-mudr-tomasem-kempnym-pomahat-potrebnym-nejen-u-nas',
            'ext': 'mp4',
            'title': 'Outdoor Films s MUDr. Tomášem Kempným: Pomáhat potřebným nejen u nás',
            'description': 'Příběh lékaře, který mění osudy pacientů na třech kontinentech.',
            'duration': 4860,
            'series': 'Outdoor Films',
            'season': 'Outdoor',
            'episode': 'Outdoor Films s MUDr. Tomášem Kempným: Pomáhat potřebným nejen u nás',
            'thumbnail': r're:https?://www\.tvnoe\.cz/.+\.jpg',
        },
        'file_minsize': None,
    }, {
        'url': 'https://www.tvnoe.cz/porad/43205-zamysleni-tomase-halika-7-nedele-velikonocni',
        'info_dict': {
            'id': '43205-zamysleni-tomase-halika-7-nedele-velikonocni',
            'ext': 'mp4',
            'title': 'Zamyšlení Tomáše Halíka: 7. neděle velikonoční',
            'description': 'md5:6bb9908efc59abe60e1c8c7c0e9bb6cd',
            'duration': 1200,
            'series': 'Zamyšlení Tomáše Halíka',
            'episode': 'Zamyšlení Tomáše Halíka: 7. neděle velikonoční',
            'thumbnail': r're:https?://www\.tvnoe\.cz/.+\.jpg',
        },
        'file_minsize': None,
    }]

    def _extract_init_player_formats(self, webpage, video_id):
        player = self._search_json(
            r'var\s+INIT_PLAYER\s*=', webpage, 'init player',
            video_id, transform_source=js_to_json, default=None)
        formats = []
        for source in traverse_obj(player, ('tracks', ..., lambda _, v: url_or_none(v['src']))):
            src_url = source['src']
            ext = mimetype2ext(source.get('type'))
            if ext == 'm3u8':
                fmts = self._extract_m3u8_formats(
                    src_url, video_id, 'mp4', m3u8_id='hls', fatal=False)
            elif ext == 'mpd':
                fmts = self._extract_mpd_formats(
                    src_url, video_id, mpd_id='dash', fatal=False)
            else:
                self.report_warning(f'Unsupported stream type: {ext}')
                continue
            formats.extend(fmts)
        return formats

    def _extract_shaka_formats(self, webpage, video_id):
        stream_url = url_or_none((self._search_regex(
            r'var\s+_url\s*=\s*(["\'])(?P<url>(?:(?!\1).)+)\1',
            webpage, 'stream URL', default=None, group='url') or '').replace('\\/', '/'))
        if not stream_url:
            return []
        ext = determine_ext(stream_url)
        if ext == 'm3u8':
            return self._extract_m3u8_formats(
                stream_url, video_id, 'mp4', m3u8_id='hls', fatal=False)
        if ext == 'mpd':
            return self._extract_mpd_formats(
                stream_url, video_id, mpd_id='dash', fatal=False)
        return [{'url': stream_url, 'ext': ext or 'mp4'}]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        formats = (
            self._extract_init_player_formats(webpage, video_id)
            or self._extract_shaka_formats(webpage, video_id))
        json_ld = self._search_json_ld(webpage, video_id, default={})
        thumb_path = unescapeHTML(self._search_regex(
            r'--img-(?:hero|cover|square):url\(([^)]+)\)',
            webpage, 'thumbnail', default='') or '').strip('\'"')

        return {
            'id': video_id,
            'formats': formats,
            **json_ld,
            'title': json_ld.get('title') or traverse_obj(
                webpage, ({find_element(cls='slide-title')}, {clean_html})),
            'description': (
                json_ld.get('description')
                or self._og_search_description(webpage, default=None)
                or clean_html(self._search_regex(
                    r'<p\s+class="">(.+?)</p>', webpage, 'description', default=None))),
            'duration': json_ld.get('duration') or parse_duration(self._search_regex(
                r'"duration"\s*:\s*"([^"]+)"', webpage, 'duration', default=None)),
            'release_date': unified_strdate(self._search_regex(
                r'Premiéra:\s*(\d{1,2}\.\d{1,2}\.\d{4})', webpage, 'release date', default=None)),
            'series': json_ld.get('series') or traverse_obj(
                webpage, ({find_element(cls='slide-parent')}, {clean_html})),
            'thumbnail': (
                self._og_search_thumbnail(webpage, default=None)
                or (urljoin('https://www.tvnoe.cz/', thumb_path) if thumb_path else None)
                or traverse_obj(webpage, (
                    {find_element(id='player-live', html=True)}, {extract_attributes},
                    'poster', {urljoin('https://www.tvnoe.cz/')}))),
        }
