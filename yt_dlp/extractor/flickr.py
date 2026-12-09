import urllib.parse

from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    format_field,
    int_or_none,
    qualities,
    traverse_obj,
)


class FlickrIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.|secure\.)?flickr\.com/photos/(?P<user>[\w\-_@]+)/(?P<id>\d+)'
    _TEST = {
        'url': 'http://www.flickr.com/photos/forestwander-nature-pictures/5645318632/in/photostream/',
        'md5': '885dda3c519ed122fe8457dbe2a6aefa',
        'info_dict': {
            'id': '5645318632',
            'ext': 'mp4',
            'description': 'Waterfalls in the Springtime at Dark Hollow Waterfalls. These are located just off of Skyline Drive in Virginia. They are only about 6/10 of a mile hike but it is a pretty steep hill and a good climb back up.',
            'title': 'Dark Hollow Waterfalls',
            'duration': 19,
            'timestamp': 1303528740,
            'upload_date': '20110423',
            'uploader_id': '10922353@N03',
            'uploader': 'Forest Wander',
            'uploader_url': 'https://www.flickr.com/photos/forestwander-nature-pictures/',
            'comment_count': int,
            'view_count': int,
            'tags': list,
            'license': 'Attribution-ShareAlike',
        },
    }
    _API_BASE_URL = 'https://api.flickr.com/services/rest?'
    # https://help.yahoo.com/kb/flickr/SLN25525.html
    _LICENSES = {
        '0': 'All Rights Reserved',
        '1': 'Attribution-NonCommercial-ShareAlike',
        '2': 'Attribution-NonCommercial',
        '3': 'Attribution-NonCommercial-NoDerivs',
        '4': 'Attribution',
        '5': 'Attribution-ShareAlike',
        '6': 'Attribution-NoDerivs',
        '7': 'No known copyright restrictions',
        '8': 'United States government work',
        '9': 'Public Domain Dedication (CC0)',
        '10': 'Public Domain Work',
    }
    _STREAM_PREFERENCE = (
        '288p', 'iphone_wifi', '100', '300', '700', '360p', 'mobile',
        'appletv', '720p', 'hd', '1080p', 'orig')
    _PLAY_STREAM_TYPES = ('700', '360p', 'mobile', 'appletv', '720p', 'hd', '1080p')

    def _call_api(self, method, video_id, api_key, note, secret=None):
        query = {
            'photo_id': video_id,
            'method': f'flickr.{method}',
            'api_key': api_key,
            'format': 'json',
            'nojsoncallback': 1,
        }
        if secret:
            query['secret'] = secret
        data = self._download_json(
            self._API_BASE_URL + urllib.parse.urlencode(query), video_id, note,
            fatal=False, errnote=False, impersonate=True)
        if not data or data.get('stat') != 'ok':
            return None
        return data

    def _play_formats(self, user, video_id, secret):
        preference = qualities(self._STREAM_PREFERENCE)
        return [{
            'format_id': stream_type,
            'url': f'https://www.flickr.com/photos/{user}/{video_id}/play/{stream_type}/{secret}/',
            'ext': 'mp4',
            'quality': preference(stream_type),
        } for stream_type in self._PLAY_STREAM_TYPES]

    def _mp4_duration(self, url, video_id):
        urlh = self._request_webpage(
            url, video_id, 'Downloading video header',
            headers={'Range': 'bytes=0-65535'}, expected_status=(200, 206),
            fatal=False, errnote=False)
        if urlh is False:
            return None
        data = urlh.read()
        idx = data.find(b'mvhd')
        if idx < 0 or idx + 24 > len(data):
            return None
        if data[idx + 4] == 1:
            if idx + 36 > len(data):
                return None
            timescale = int.from_bytes(data[idx + 24:idx + 28], 'big')
            duration = int.from_bytes(data[idx + 28:idx + 36], 'big')
        else:
            timescale = int.from_bytes(data[idx + 16:idx + 20], 'big')
            duration = int.from_bytes(data[idx + 20:idx + 24], 'big')
        if not timescale:
            return None
        return round(duration / timescale)

    def _real_extract(self, url):
        video_id = self._match_id(url)
        url_user = self._match_valid_url(url).group('user')

        api_key = traverse_obj(self._download_json(
            'https://www.flickr.com/hermes_error_beacon.gne', video_id,
            'Downloading api key', impersonate=True, fatal=False, errnote=False), 'site_key')

        video_info = traverse_obj(
            api_key and self._call_api(
                'photos.getInfo', video_id, api_key, 'Downloading video info'), 'photo')

        if video_info:
            if video_info.get('media') != 'video':
                raise ExtractorError('not a video', expected=True)
            owner = video_info.get('owner') or {}
            uploader_id = owner.get('nsid')
            uploader_path = owner.get('path_alias') or uploader_id or url_user
            secret = video_info.get('secret')
            streams = traverse_obj(self._call_api(
                'video.getStreamInfo', video_id, api_key,
                'Downloading streams info', secret), 'streams', 'stream')
            preference = qualities(self._STREAM_PREFERENCE)
            formats = [{
                'format_id': str(stream.get('type')),
                'url': stream['_content'],
                'quality': preference(str(stream.get('type'))),
            } for stream in streams or [] if stream.get('_content')]
            if not formats and uploader_path and secret:
                formats = self._play_formats(uploader_path, video_id, secret)
            if formats:
                return {
                    'id': video_id,
                    'title': video_info['title']['_content'],
                    'description': video_info.get('description', {}).get('_content'),
                    'formats': formats,
                    'timestamp': int_or_none(video_info.get('dateuploaded')),
                    'duration': (
                        int_or_none(traverse_obj(video_info, ('video', 'duration')))
                        or self._mp4_duration(formats[-1]['url'], video_id)),
                    'uploader_id': uploader_id,
                    'uploader': owner.get('realname'),
                    'uploader_url': format_field(uploader_path, None, 'https://www.flickr.com/photos/%s/'),
                    'comment_count': int_or_none(traverse_obj(video_info, ('comments', '_content'))),
                    'view_count': int_or_none(video_info.get('views')),
                    'tags': [tag.get('_content') for tag in traverse_obj(video_info, ('tags', 'tag', ...)) or []],
                    'license': self._LICENSES.get(str(video_info['license'])) if video_info.get('license') is not None else None,
                }

        webpage = self._download_webpage(url, video_id, impersonate=True)
        model = self._search_json(
            r'modelExport\s*:', webpage, 'model export', video_id, default=None)
        photo = traverse_obj(model, ('main', 'photo-models', 0, 'data', {dict})) or {}
        if not photo:
            nextjs = self._search_nextjs_v13_data(webpage, video_id, fatal=False)
            for value in traverse_obj(nextjs, (..., {dict})) or ():
                candidate = value.get('photo') if isinstance(value.get('photo'), dict) else value
                if str(candidate.get('id')) == video_id and candidate.get('secret'):
                    photo = candidate
                    break
        if photo.get('mediaType') != 'video' and not photo.get('isVideo'):
            raise ExtractorError('not a video', expected=True)
        owner = (
            traverse_obj(photo, ('owner', 'data', {dict}))
            or traverse_obj(photo, ('owner', {dict})) or {})
        uploader_id = owner.get('id') or owner.get('nsid')
        uploader_path = owner.get('pathAlias') or uploader_id or url_user
        secret = photo['secret']
        formats = self._play_formats(uploader_path, video_id, secret)
        head_meta = traverse_obj(model, ('main', 'photo-head-meta-models', 0, 'data', {dict})) or {}
        stats = traverse_obj(model, ('main', 'photo-stats-models', 0, 'data', {dict})) or {}
        engagement = (
            traverse_obj(photo, ('engagement', 'data', {dict}))
            or traverse_obj(photo, ('engagement', {dict})) or {})
        tags = [t.strip() for t in (head_meta.get('keywords') or '').split(',') if t.strip()]
        if not tags:
            tags = traverse_obj(photo, ('tags', ..., {str})) or [
                tag.get('_content') for tag in traverse_obj(photo, ('tags', ...)) or []
                if isinstance(tag, dict)]
        return {
            'id': video_id,
            'title': photo['title'],
            'description': photo.get('description'),
            'formats': formats,
            'timestamp': int_or_none(stats.get('datePosted') or photo.get('date_uploaded')),
            'duration': self._mp4_duration(formats[-1]['url'], video_id),
            'uploader_id': uploader_id,
            'uploader': owner.get('realname') or owner.get('realName'),
            'uploader_url': format_field(uploader_path, None, 'https://www.flickr.com/photos/%s/'),
            'comment_count': int_or_none(engagement.get('commentCount')),
            'view_count': int_or_none(engagement.get('viewCount')),
            'tags': tags,
            'license': self._LICENSES.get(str(photo['license'])) if photo.get('license') is not None else None,
        }
