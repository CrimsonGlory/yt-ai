from .common import InfoExtractor
from ..utils import (
    float_or_none,
    int_or_none,
    js_to_json,
    url_or_none,
    urlhandle_detect_ext,
)
from ..utils.traversal import traverse_obj


class XiaoHongShuIE(InfoExtractor):
    _VALID_URL = r'https?://www\.xiaohongshu\.com/(?:explore|discovery/item)/(?P<id>[\da-f]+)'
    IE_DESC = '小红书'
    _TESTS = [
        {
            'url': 'https://www.xiaohongshu.com/explore/68e880c0000000000301a257?xsec_token=AB5yMNNKrLn5kLE3kSv1c2A5Zww9eIgbZtAPM_e5SRA2g=&xsec_source=pc_feed',
            'md5': '1422690be791763383cfc7c94fbfd060',
            'params': {
                # Origin (`direct`) availability flaps and changes the --test hash
                'format': 'best[format_id!=direct]',
            },
            'info_dict': {
                'id': '68e880c0000000000301a257',
                'ext': 'mp4',
                'uploader_id': '5c0e70b4f7e8b9080dd404d9',
                'description': 'md5:a4a58aa205ea5f74e2dd369914d340bd',
                'title': '秋日烟火气大餐鲜虾豆腐煲：好吃低卡又简单',
                'tags': ['做菜我是认真的', '中式养胃计划', '懒人食谱', '减脂减肥吃这些', '低卡低脂', '一人食吃什么', '家常菜', '超级下饭的家常菜', '热气腾腾的三餐', '蔡成的菜'],
                'duration': 97.451,
                'thumbnail': r're:https?://(?:sns-webpic-qc\.xhscdn\.com/\d+/[\da-f]+/[^/]+|sns-web-[^./]+\.rednotecdn\.com/.+)',
            },
        },
        {
            'url': 'https://www.xiaohongshu.com/explore/6ab88861000000001801514e?xsec_token=ABDkte3IkodvO27CdPu5gtHV_0WUSGdZybgRKYeqJpIHc=',
            'skip': 'video gone',
            'md5': '993a6c422dd804541649ab765a3b9cfc',
            'params': {
                # Origin (`direct`) availability flaps and changes the --test hash
                'format': 'best[format_id!=direct]',
            },
            'info_dict': {
                'id': '6ab88861000000001801514e',
                'ext': 'mp4',
                'uploader_id': '5f9996ff00000000010094da',
                'description': '太近了每次哥哥一靠近又忍不住拉焦距，然后就会获得超美的怼脸哥哥#薛之谦[话题]# #薛之谦演唱会[话题]# #薛之谦万兽之王巡回演唱会[话题]#',
                'title': '问世间哪有更完美',
                'tags': ['薛之谦', '薛之谦演唱会', '薛之谦万兽之王巡回演唱会'],
                'duration': 22.035,
                'thumbnail': r're:https?://(?:sns-webpic-qc\.xhscdn\.com/\d+/[\da-f]+/[^/]+|sns-web-[^./]+\.rednotecdn\.com/.+)',
            },
        },
        {
            'url': 'https://www.xiaohongshu.com/explore/6a659058000000001102f1e0?xsec_token=ABUgG3KfS3vZg1s5gjDbRERjrojNlutU67j2MvIkDz3lw=',
            'skip': 'video gone',
            'md5': '0985c9df4c41bbfa3c52c19537138b72',
            'info_dict': {
                'id': '6a659058000000001102f1e0',
                'ext': 'mp4',
                'uploader_id': '5b9767cffc027700014d8f4c',
                'description': '希望奥德赛出来打脸我。\n#奥德赛[话题]# #tomholland[话题]# #安妮海瑟薇[话题]#',
                'title': '这…小蜘蛛的演技…？？？',
                'tags': ['奥德赛', 'tomholland', '安妮海瑟薇'],
                'duration': 22.491,
                'thumbnail': r're:https?://(?:sns-webpic-qc\.xhscdn\.com/\d+/[\da-f]+/[^/]+|sns-web-[^./]+\.rednotecdn\.com/.+)',
            },
        },
        {
            'url': 'https://www.xiaohongshu.com/explore/6411cf99000000001300b6d9',
            'md5': '2a87a77ddbedcaeeda8d7eae61b61228',
            'info_dict': {
                'id': '6411cf99000000001300b6d9',
                'ext': 'mp4',
                'uploader_id': '5c31698d0000000007018a31',
                'description': '#今日快乐今日发[话题]# #吃货薯看这里[话题]# #香妃蛋糕[话题]# #小五卷蛋糕[话题]# #新手蛋糕卷[话题]#',
                'title': '香妃蛋糕也太香了吧🔥不需要卷❗️绝对的友好',
                'tags': ['今日快乐今日发', '吃货薯看这里', '香妃蛋糕', '小五卷蛋糕', '新手蛋糕卷'],
                'duration': 101.726,
                'thumbnail': r're:https?://sns-webpic-qc\.xhscdn\.com/\d+/[a-z0-9]+/[\w]+',
            },
            'skip': 'video gone',
        },
        {
            'url': 'https://www.xiaohongshu.com/discovery/item/674051740000000007027a15?xsec_token=CBgeL8Dxd1ZWBhwqRd568gAZ_iwG-9JIf9tnApNmteU2E=',
            'info_dict': {
                'id': '674051740000000007027a15',
                'ext': 'mp4',
                'title': '相互喜欢就可以了',
                'uploader_id': '63439913000000001901f49a',
                'duration': 28.073,
                'description': '#广州[话题]# #深圳[话题]# #香港[话题]# #街头采访[话题]# #是你喜欢的类型[话题]#',
                'thumbnail': r're:https?://sns-webpic-qc\.xhscdn\.com/\d+/[\da-f]+/[^/]+',
                'tags': ['广州', '深圳', '香港', '街头采访', '是你喜欢的类型'],
            },
            'skip': 'video gone',
        },
    ]

    def _real_extract(self, url):
        display_id = self._match_id(url)
        webpage = self._download_webpage(url, display_id, impersonate=True)
        initial_state = self._search_json(
            r'window\.__INITIAL_STATE__\s*=', webpage, 'initial state', display_id, transform_source=js_to_json,
        )

        note_info = traverse_obj(initial_state, ('note', 'noteDetailMap', display_id, 'note'))
        video_info = traverse_obj(note_info, ('video', 'media', 'stream', ..., ...))

        formats = []
        for info in video_info:
            format_info = traverse_obj(
                info,
                {
                    'fps': ('fps', {int_or_none}),
                    'width': ('width', {int_or_none}),
                    'height': ('height', {int_or_none}),
                    'vcodec': ('videoCodec', {str}),
                    'acodec': ('audioCodec', {str}),
                    'abr': ('audioBitrate', {int_or_none(scale=1000)}),
                    'vbr': ('videoBitrate', {int_or_none(scale=1000)}),
                    'audio_channels': ('audioChannels', {int_or_none}),
                    'tbr': ('avgBitrate', {int_or_none(scale=1000)}),
                    'format': ('qualityType', {str}),
                    'filesize': ('size', {int_or_none}),
                    'duration': ('duration', {float_or_none(scale=1000)}),
                },
            )

            formats.extend(
                traverse_obj(
                    info, (('masterUrl', ('backupUrls', ...)), {lambda u: url_or_none(u) and {'url': u, **format_info}}),
                ),
            )

        if origin_key := traverse_obj(note_info, ('video', 'consumer', 'originVideoKey', {str})):
            # Not using a head request because of false negatives
            urlh = self._request_webpage(
                f'https://sns-video-bd.xhscdn.com/{origin_key}',
                display_id,
                'Checking original video availability',
                'Original video is not available',
                fatal=False,
            )
            if urlh:
                formats.append(
                    {
                        'format_id': 'direct',
                        'ext': urlhandle_detect_ext(urlh, default='mp4'),
                        'filesize': int_or_none(urlh.get_header('Content-Length')),
                        'url': urlh.url,
                        'quality': 1,
                    },
                )

        thumbnails = []
        for image_info in traverse_obj(note_info, ('imageList', ...)):
            thumbnail_info = traverse_obj(
                image_info,
                {
                    'height': ('height', {int_or_none}),
                    'width': ('width', {int_or_none}),
                },
            )
            for thumb_url in traverse_obj(image_info, (('urlDefault', 'urlPre'), {url_or_none})):
                thumbnails.append(
                    {
                        'url': thumb_url,
                        **thumbnail_info,
                    },
                )

        info = {
            'id': display_id,
            'formats': formats,
            'thumbnails': thumbnails,
            **traverse_obj(
                note_info,
                {
                    'title': ('title', {str}),
                    'description': ('desc', {str}),
                    'tags': ('tagList', ..., 'name', {str}),
                    'uploader_id': ('user', 'userId', {str}),
                },
            ),
        }
        # Stream duration is milliseconds; capa.duration is whole seconds.
        info['duration'] = (
            traverse_obj(formats, (..., 'duration', {float_or_none}, any))
            or traverse_obj(note_info, ('video', 'capa', 'duration', {float_or_none}))
        )
        info['title'] = (
            info.get('title')
            or self._og_search_title(webpage, default=None)
            or self._html_search_meta(['og:title', 'twitter:title'], webpage, default=None)
            or display_id
        )
        return info
