from .youtube import YoutubeIE
from .zdf import ZDFBaseIE
from ..networking.exceptions import SSLError
from ..utils import (
    ExtractorError,
    int_or_none,
    merge_dicts,
    try_get,
    unified_timestamp,
)


class PhoenixIE(ZDFBaseIE):
    IE_NAME = 'phoenix.de'
    _VALID_URL = r'https?://(?:www\.)?phoenix\.de/(?:[^/?#]+/)*[^/?#&]*-a-(?P<id>\d+)\.html'
    _TESTS = [{
        'url': 'https://www.phoenix.de/sendungen/gespraeche/phoenix-tagesgespraech/mit-adis-ahmetovic-aussen-a-5237097.html',
        'skip': 'phoenix.de is parked at united-domains; HTTPS fails with TLS unrecognized_name',
        'info_dict': {
            'id': '261002_phx_tg_ahmetovic_logo',
            'ext': 'mp4',
            'title': 'Friedenspreis an NATO: "Bündnis steht für Sicherheit"',
            'description': 'md5:ec1e40d38dc7464fa5c4bc31cc1d4139',
            'duration': 506.0,
            'timestamp': 1790927280,
            'upload_date': '20261002',
            'uploader': 'Phoenix',
            'thumbnail': 'https://www.phoenix.de/sixcms/media.php/21/261002_tg_ahmetovic-001_02127.jpg',
            'series': 'phoenix tagesgespräch',
            'episode': 'Friedenspreis an NATO: "Bündnis steht für Sicherheit"',
        },
    }, {
        'url': 'https://www.phoenix.de/sendungen/dokumentationen/marokkos-verlorene-kinder-a-5223903.html',
        'skip': 'video gone',
        'md5': '1e68ad7c98f1b178f764eb95783ce4b0',
        'info_dict': {
            'id': '260731_phx_marokkoskinder_logo',
            'ext': 'mp4',
            'title': 'Harraga - Marokkos verlorene Kinder',
            'description': 'Im spanischen Melilla in Marokko stranden Hunderte von marokkanischen Kindern, um nach Europa zu kommen. Sie wachsen in einem Dauerzustand des Wartens auf, mitten in der Pubertät, ohne Eltern. Sie nennen sich Harragas.',
            'duration': 3588.0,
            'timestamp': 1785496380,
            'upload_date': '20260731',
            'uploader': 'Phoenix',
            'thumbnail': 'https://www.phoenix.de/sixcms/media.php/21/backdrop-stage-16-9-marokko-verlorene-kinder.jpg',
            'series': 'Dokumentationen',
            'episode': 'Harraga - Marokkos verlorene Kinder',
        },
    }, {
        'url': 'https://www.phoenix.de/sendungen/dokumentationen/spitzbergen-a-893349.html',
        'skip': 'HTTP Error 403',
        'md5': 'a79e86d9774d0b3f2102aff988a0bd32',
        'info_dict': {
            'id': '221215_phx_spitzbergen',
            'ext': 'mp4',
            'title': 'Spitzbergen',
            'description': 'Film von Tilmann Bünz',
            'duration': 728.0,
            'timestamp': 1555600500,
            'upload_date': '20190418',
            'uploader': 'Phoenix',
            'thumbnail': 'https://www.phoenix.de/sixcms/media.php/21/Bergspitzen1.png',
            'series': 'Dokumentationen',
            'episode': 'Spitzbergen',
        },
    }, {
        'url': 'https://www.phoenix.de/entwicklungen-in-russland-a-2044720.html',
        'only_matching': True,
    }, {
        # no media
        'url': 'https://www.phoenix.de/sendungen/dokumentationen/mit-dem-jumbo-durch-die-nacht-a-89625.html',
        'only_matching': True,
    }, {
        # Same as https://www.zdf.de/politik/phoenix-sendungen/die-gesten-der-maechtigen-100.html
        'url': 'https://www.phoenix.de/sendungen/dokumentationen/gesten-der-maechtigen-i-a-89468.html?ref=suche',
        'only_matching': True,
    }]

    def _real_extract(self, url):
        article_id = self._match_id(url)

        try:
            article = self._download_json(
                f'https://www.phoenix.de/response/id/{article_id}', article_id,
                'Downloading article JSON')
        except ExtractorError as e:
            if isinstance(e.cause, SSLError) or 'unrecognized name' in str(e).lower():
                raise ExtractorError(
                    'phoenix.de is parked at united-domains and no longer serves video',
                    expected=True)
            raise

        video = None
        for item in article.get('absaetze') or []:
            if not isinstance(item, dict) or not item:
                continue
            if item.get('typ') in ('video', 'video-youtube', 'video-smubl') or item.get('basename') or item.get('content'):
                video = item
                break
        if not video:
            raise ExtractorError('No video in this article', expected=True)

        title = video.get('titel') or article.get('subtitel') or article.get('titel')

        if video.get('typ') == 'video-youtube':
            video_id = video['id']
            return self.url_result(
                video_id, ie=YoutubeIE.ie_key(), video_id=video_id,
                video_title=title)

        video_id = str(video.get('basename') or video.get('content'))

        details = self._download_json(
            'https://www.phoenix.de/php/mediaplayer/data/beitrags_details.php',
            video_id, 'Downloading details JSON', query={
                'ak': 'web',
                'ptmd': 'true',
                'id': video_id,
                'profile': 'player2',
            })

        title = title or details['title']
        content_id = details['tracking']['nielsen']['content']['assetid']

        info = self._extract_ptmd(
            f'https://tmd.phoenix.de/tmd/2/android_native_6/vod/ptmd/phoenix/{content_id}',
            content_id)

        duration = int_or_none(try_get(
            details, lambda x: x['tracking']['nielsen']['content']['length']))
        timestamp = unified_timestamp(details.get('editorialDate'))
        series = try_get(
            details, lambda x: x['tracking']['nielsen']['content']['program'],
            str)
        episode = title if details.get('contentType') == 'episode' else None

        teaser_images = try_get(details, lambda x: x['teaserImageRef']['layouts'], dict) or {}
        thumbnails = self._extract_thumbnails(teaser_images)

        return merge_dicts(info, {
            'id': content_id,
            'title': title,
            'description': details.get('leadParagraph'),
            'duration': duration,
            'thumbnails': thumbnails,
            'timestamp': timestamp,
            'uploader': details.get('tvService'),
            'series': series,
            'episode': episode,
        })
