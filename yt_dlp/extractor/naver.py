import itertools
import re
import urllib.parse

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    clean_html,
    determine_ext,
    dict_get,
    float_or_none,
    int_or_none,
    join_nonempty,
    limit_length,
    make_archive_id,
    parse_codecs,
    parse_iso8601,
    parse_qs,
    try_get,
    update_url_query,
    url_or_none,
)
from ..utils.traversal import traverse_obj


class NaverBaseIE(InfoExtractor):
    _CAPTION_EXT_RE = r'\.(?:ttml|vtt)'

    @staticmethod
    def process_subtitles(vod_data, process_url):
        ret = {'subtitles': {}, 'automatic_captions': {}}
        for caption in traverse_obj(vod_data, ('captions', 'list', ...)):
            caption_url = caption.get('source')
            if not caption_url:
                continue
            type_ = 'automatic_captions' if caption.get('type') == 'auto' else 'subtitles'
            lang = caption.get('locale') or join_nonempty('language', 'country', from_dict=caption) or 'und'
            if caption.get('type') == 'fan':
                lang += '_fan{}'.format(next(i for i in itertools.count(1) if f'{lang}_fan{i}' not in ret[type_]))
            ret[type_].setdefault(lang, []).extend({
                'url': sub_url,
                'name': join_nonempty('label', 'fanName', from_dict=caption, delim=' - '),
            } for sub_url in process_url(caption_url))
        return ret

    def _extract_video_info(self, video_id, vid, key):
        video_data = self._download_json(
            'http://play.rmcnmv.naver.com/vod/play/v2.0/' + vid,
            video_id, query={
                'key': key,
            })
        meta = video_data['meta']
        title = meta['subject']
        formats = []
        get_list = lambda x: try_get(video_data, lambda y: y[x + 's']['list'], list) or []

        def extract_formats(streams, stream_type, query={}):
            for stream in streams:
                stream_url = stream.get('source')
                if not stream_url:
                    continue
                stream_url = update_url_query(stream_url, query)
                encoding_option = stream.get('encodingOption', {})
                bitrate = stream.get('bitrate', {})
                formats.append({
                    'format_id': '{}_{}'.format(stream.get('type') or stream_type, dict_get(encoding_option, ('name', 'id'))),
                    'url': stream_url,
                    'ext': 'mp4',
                    'width': int_or_none(encoding_option.get('width')),
                    'height': int_or_none(encoding_option.get('height')),
                    'vbr': int_or_none(bitrate.get('video')),
                    'abr': int_or_none(bitrate.get('audio')),
                    'filesize': int_or_none(stream.get('size')),
                    'protocol': 'm3u8_native' if stream_type == 'HLS' else None,
                    'extra_param_to_segment_url': urllib.parse.urlencode(query, doseq=True) if stream_type == 'HLS' else None,
                })

        extract_formats(get_list('video'), 'H264')
        for stream_set in video_data.get('streams', []):
            query = {}
            for param in stream_set.get('keys', []):
                query[param['name']] = param['value']
            stream_type = stream_set.get('type')
            videos = stream_set.get('videos')
            if videos:
                extract_formats(videos, stream_type, query)
            elif stream_type == 'HLS':
                stream_url = stream_set.get('source')
                if not stream_url:
                    continue
                formats.extend(self._extract_m3u8_formats(
                    update_url_query(stream_url, query), video_id,
                    'mp4', 'm3u8_native', m3u8_id=stream_type, fatal=False))

        replace_ext = lambda x, y: re.sub(self._CAPTION_EXT_RE, '.' + y, x)

        def get_subs(caption_url):
            if re.search(self._CAPTION_EXT_RE, caption_url):
                return [
                    replace_ext(caption_url, 'ttml'),
                    replace_ext(caption_url, 'vtt'),
                ]
            return [caption_url]

        user = meta.get('user', {})

        return {
            'id': video_id,
            'title': title,
            'formats': formats,
            'thumbnail': try_get(meta, lambda x: x['cover']['source']),
            'view_count': int_or_none(meta.get('count')),
            'uploader_id': user.get('id'),
            'uploader': user.get('name'),
            'uploader_url': user.get('url'),
            **self.process_subtitles(video_data, get_subs),
        }


class NaverIE(InfoExtractor):
    IE_NAME = 'naver'
    IE_DESC = 'NAVER'

    _SERVICE_TYPE_MAP = {
        'BLOG': 'BLOG',
        'CHZZK': 'CHZZK',
        'CLIP': 'CLIP',
        'ENTER': 'ENTER',
        'KNOWLEDGE': 'KNOWLEDGE',
        'KNOWLEDGE_PLUS': 'KNOWLEDGE_PLUS',
        'MOMENT': 'BLOG',
        'MYPLACE': 'MY_PLACE',
        'MY_PLACE': 'MY_PLACE',
        'NAVER_TV': 'NAVER_TV',
        'NEWS': 'NEWS',
        'NOW': 'NAVER_TV',
        'NTV': 'NAVER_TV',
        'SHOPPING': 'SHOPPING',
        'SHOPPINGLIVE': 'SHOPPING',
        'SPORTS': 'SPORTS',
    }
    _VALID_URL = [
        r'https?://m\.naver\.com/shorts(?:/oembed|/content-modal)?/?\?(?:[^#]+&)?seedMediaId=(?P<id>[0-9A-Fa-f]+)(?:[&#]|$)',
        r'https?://(?:m\.)?clip\.naver\.com/contents/?\?(?:[^#]+&)?seedMediaId=(?P<id>[0-9A-Fa-f]+)(?:[&#]|$)',
        r'https?://(?:m\.)?tv(?:cast)?\.naver\.com/(?:v|embed)/(?P<id>\d+)',
    ]
    _TESTS = [{
        'url': 'https://m.naver.com/shorts/?seedMediaId=4B40C2B7F4BC7C7BBA5237C5E3CED1ADEAF5&serviceType=NTV',
        'info_dict': {
            'id': '4B40C2B7F4BC7C7BBA5237C5E3CED1ADEAF5',
            'ext': 'mp4',
            'title': '[9월 모의고사 해설강의][수학_김상희] 수학 A형 16~20번',
            'channel': '메가스터디, 합격불변의 법칙',
            'channel_id': 'megastudy',
            'channel_url': 'https://tv.naver.com/megastudy',
            'comment_count': int,
            'description': 'md5:1d9e71010342fa8fd5c46d410c318a00',
            'duration': 2118.38,
            'thumbnail': r're:https?://.+',
            'timestamp': 1378200754,
            'upload_date': '20130903',
            'view_count': int,
            '_old_archive_ids': ['naver 81652'],
        },
    }, {
        'url': 'https://m.naver.com/shorts/?seedMediaId=CE0E9408962520B4F6F865AF1DF3F1EC10CC&serviceType=CLIP',
        'info_dict': {
            'id': 'CE0E9408962520B4F6F865AF1DF3F1EC10CC',
            'ext': 'mp4',
            'title': 'md5:3a665864d7440a10e333aaaa5dd98db8',
            'channel': 'tvN Joy',
            'channel_id': 'tvnjoy_official',
            'channel_is_verified': True,
            'channel_url': 'https://clip.naver.com/@tvnjoy_official',
            'comment_count': int,
            'description': 'md5:70ce9e6aecf30158ad8bea043ea7a455',
            'duration': 16.235,
            'like_count': int,
            'thumbnail': r're:https?://.+',
            'timestamp': 1796305200,
            'upload_date': '20261203',
            'view_count': int,
        },
    }, {
        'url': 'https://m.naver.com/shorts/oembed/?seedMediaId=FE1E5FD05C1E06E28028BB9EAD3D6B3A7A4A&serviceType=NTV',
        'skip': 'geo-restricted to Korea',
        'info_dict': {
            'id': 'FE1E5FD05C1E06E28028BB9EAD3D6B3A7A4A',
            'ext': 'mp4',
            'title': 'KIA-KT 풀영상',
            'channel': 'KBO리그 kt 홈경기 영상',
            'channel_id': 'ktwizvod',
            'channel_url': 'https://tv.naver.com/ktwizvod',
            'comment_count': int,
            'thumbnail': r're:https?://.+',
            'timestamp': 1619944342,
            'upload_date': '20210502',
            'view_count': int,
            '_old_archive_ids': ['naver 19961840'],
        },
    }, {
        'url': 'http://tv.naver.com/v/81652',
        'info_dict': {
            'id': '4B40C2B7F4BC7C7BBA5237C5E3CED1ADEAF5',
            'ext': 'mp4',
            'title': '[9월 모의고사 해설강의][수학_김상희] 수학 A형 16~20번',
            'channel': '메가스터디, 합격불변의 법칙',
            'channel_id': 'megastudy',
            'channel_url': 'https://tv.naver.com/megastudy',
            'comment_count': int,
            'description': 'md5:1d9e71010342fa8fd5c46d410c318a00',
            'duration': 2118.38,
            'thumbnail': r're:https?://.+',
            'timestamp': 1378200754,
            'upload_date': '20130903',
            'view_count': int,
            '_old_archive_ids': ['naver 81652'],
        },
        'params': {'skip_download': True},
    }, {
        'url': 'https://clip.naver.com/contents?serviceType=CLIP&seedMediaId=CE0E9408962520B4F6F865AF1DF3F1EC10CC',
        'only_matching': True,
    }, {
        'url': 'https://m.naver.com/shorts/content-modal/?serviceType=CLIP&seedMediaId=CE0E9408962520B4F6F865AF1DF3F1EC10CC',
        'only_matching': True,
    }, {
        'url': 'http://tvcast.naver.com/v/81652',
        'only_matching': True,
    }, {
        'url': 'https://tv.naver.com/embed/81652',
        'only_matching': True,
    }]

    def _extract_formats(self, content, video_id):
        formats = []
        for representation in traverse_obj(content, (
            'vod', 'playback', 'MPD', ..., 'Period', ...,
            'AdaptationSet', ..., 'Representation', ..., {dict},
        )):
            codecs = traverse_obj(representation, ('@codecs', {parse_codecs})) or {}
            source_url = traverse_obj(representation, ('BaseURL', 0, {url_or_none}))
            ext = determine_ext(source_url)
            if ext in ('mp4', 'm4v', 'm4a'):
                prefix, protocol = 'http', None
                ext = 'mp4' if ext == 'm4v' else ext
            elif source_url := traverse_obj(representation, (
                '@nvod:m3u', {url_or_none},
            )):
                prefix, protocol = 'hls', 'm3u8_native'
                ext = 'm4a' if codecs.get('vcodec') == 'none' else 'mp4'
            else:
                self.report_warning(
                    'Skipping formats with missing or unsupported URLs', video_id, only_once=True)
                continue

            formats.append({
                'ext': ext,
                'format_id': join_nonempty(prefix, representation.get('@id')),
                'protocol': protocol,
                'url': source_url,
                **codecs,
                **traverse_obj(representation, {
                    'asr': ('@audioSamplingRate', {int_or_none}),
                    'fps': ('@frameRate', {float_or_none}),
                    'height': ('@height', {int_or_none}),
                    'tbr': ('@bandwidth', {float_or_none(scale=1000)}),
                    'width': ('@width', {int_or_none}),
                }),
            })
        self._remove_duplicate_formats(formats)

        return formats

    def _real_extract(self, url):
        video_id = self._match_id(url)
        query = parse_qs(url)
        if 'seedMediaId' not in query:
            urlh = self._request_webpage(url, video_id)
            query = parse_qs(urlh.url)
            video_id = traverse_obj(query, ('seedMediaId', -1, {str}))
            if not video_id:
                raise ExtractorError('Unable to extract Naver clip seed', expected=True)

        service_type = traverse_obj(query, ('serviceType', -1, {self._SERVICE_TYPE_MAP.get}))
        if not service_type:
            raise ExtractorError(
                'Missing or unsupported serviceType', expected='serviceType' not in query)

        card = self._download_json(
            'https://creatorhub-api.naver.com/api/v9.0/clipviewer/card', video_id, query={
                'seedMediaId': video_id,
                'serviceType': service_type,
            }, headers={
                'Origin': 'https://m.naver.com',
                'Referer': 'https://m.naver.com/',
            })
        content = traverse_obj(card, ('body', 'card', 'content', {dict}))
        if error := traverse_obj(content, ('error', {dict})):
            err_code = traverse_obj(error, ('errorCode', {str}))
            err_msg = traverse_obj(error, ('errorTitle', {clean_html}))
            if err_code == 'COUNTRY_LOCK':
                self.raise_geo_restricted(err_msg, countries=['KR'])
            if err_code or err_msg:
                raise ExtractorError(join_nonempty(err_code, err_msg, delim=': '))

        return {
            'id': video_id,
            'formats': self._extract_formats(content, video_id),
            **traverse_obj(content, {
                'title': (('title', 'description'), {clean_html}, filter, {limit_length(length=72)}, any),
                'channel_is_verified': ('profile', 'official', {bool}),
                'description': ('description', {str.strip}, filter),
                'duration': ('videoQuality', 'duration', {float_or_none}),
                'thumbnail': ('thumbnailImageUrl', {url_or_none}),
                'timestamp': ('publishedTime', {parse_iso8601}),
                'view_count': ('count', {int_or_none}),
                '_old_archive_ids': (
                    {lambda x: x if x.get('serviceType') == 'NTV' else None},
                    'contentId', {str}, filter, {lambda x: [make_archive_id(self, x)]}),
            }),
            **traverse_obj(content, ('channel', {
                'channel': ('channelName', {clean_html}, filter),
                'channel_id': ('channelId', {str}, filter),
                'channel_url': ('homePcUrl', {url_or_none}),
            })),
            **traverse_obj(content, ('interaction', {
                'comment_count': ('comment', 'count', {int_or_none}),
                'like_count': ('like', 'reactions', lambda _, v: v['reactionType'] == 'like', 'count', {int_or_none}, any),
            })),
            **traverse_obj(content, ('profile', {
                'channel': ('nickname', {clean_html}, filter),
                'channel_id': ('clipId', {str}, filter),
                'channel_url': ('endUrl', {url_or_none}),
            })),
        }
