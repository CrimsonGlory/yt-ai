from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    clean_html,
    clean_podcast_url,
    format_field,
    int_or_none,
    parse_iso8601,
    str_or_none,
    url_or_none,
)
from ..utils.traversal import require, traverse_obj


class SpotifyPodcastersIE(InfoExtractor):
    IE_NAME = 'spotify:podcasters'
    IE_DESC = 'Spotify for Creators (podcasters.spotify.com)'
    _VALID_URL = r'https?://(?:podcasters|creators)\.spotify\.com/pod/(?:show|profile)/(?P<show>[^/?#]+)/(?:embed/)?episodes/(?:[^/?#]*-)?(?P<id>e[0-9a-z]+)'
    _EMBED_REGEX = [rf'<iframe[^>]+\bsrc=["\'](?P<url>{_VALID_URL})']
    _TESTS = [{
        'url': 'https://podcasters.spotify.com/pod/show/thelolpodcast/episodes/Meet-My-Secret-Girlfriend-e2iukcg',
        'md5': 'baa8e00189700dce33f916909f0f6982',
        'info_dict': {
            'id': 'e2iukcg',
            'ext': 'mp3',
            'title': 'Meet My Secret Girlfriend…',
            'description': 'Maverick Has A Secret Girlfriend!',
            'thumbnail': r're:https://.+\.(?:jpg|png)',
            'duration': 2964,
            'timestamp': 1714232706,
            'upload_date': '20240427',
            'series': 'The LOL Podcast',
            'series_id': 'e49c8c60',
            'episode': 'Meet My Secret Girlfriend…',
            'channel': 'The LOL Podcast',
            'channel_id': 'thelolpodcast',
            'channel_url': 'https://creators.spotify.com/pod/profile/thelolpodcast',
            'creators': ['Cash, Maverick, Kate, Harper, Kenzie'],
            'categories': ['Comedy'],
            'language': 'en',
            'age_limit': 0,
        },
    }, {
        'url': 'https://creators.spotify.com/pod/profile/thelolpodcast/episodes/Meet-My-Secret-Girlfriend-e2iukcg',
        'only_matching': True,
    }, {
        'url': 'https://creators.spotify.com/pod/show/thelolpodcast/episodes/Meet-My-Secret-Girlfriend-e2iukcg',
        'only_matching': True,
    }, {
        'url': 'https://podcasters.spotify.com/pod/show/thelolpodcast/embed/episodes/Meet-My-Secret-Girlfriend-e2iukcg',
        'only_matching': True,
    }]
    _API_BASE = 'https://creators.spotify.com/pod/api/v3'

    def _real_extract(self, url):
        episode_id = self._match_id(url)
        data = self._download_json(
            f'{self._API_BASE}/episodes/{episode_id}', episode_id,
            headers={'Accept': 'application/json'})
        episode = traverse_obj(data, ('episode', {dict}, {require('episode')}))
        if episode.get('isDeleted'):
            self.raise_no_formats('This episode has been deleted', expected=True, video_id=episode_id)

        media_url = traverse_obj(data, (
            (('episodeAudios', ..., ('audioUrl', 'url')),
             ('episode', 'episodeEnclosureUrl')),
            {url_or_none}, {clean_podcast_url}, any))
        if not media_url:
            self.raise_no_formats('No public episode media', expected=True, video_id=episode_id)

        return {
            'id': str_or_none(episode.get('episodeId')) or episode_id,
            'url': media_url,
            'vcodec': 'none',
            **traverse_obj(episode, {
                'title': ('title', {str}),
                'description': ('description', {clean_html}),
                'thumbnail': ('episodeImage', {url_or_none}),
                'duration': ('duration', {int_or_none(scale=1000)}),
                'timestamp': ('publishOn', {parse_iso8601}),
                'episode': ('title', {str}),
                'series_id': ('stationId', {str_or_none}),
                'age_limit': ('podcastEpisodeIsExplicit', {lambda x: 18 if x else 0}),
            }),
            **traverse_obj(data, {
                'series': ('podcastMetadata', 'podcastName', {str}),
                'channel': ('podcastMetadata', 'podcastName', {str}),
                'channel_id': ('creator', 'vanitySlug', {str}),
                'channel_url': ('creator', 'vanitySlug', {str}, {
                    format_field(template='https://creators.spotify.com/pod/profile/%s')}),
                'creators': ('podcastMetadata', 'podcastAuthorName', {str}, filter, all, filter),
                'categories': ('podcastMetadata', 'podcastCategory', {str}, filter, all, filter),
                'language': ('podcastMetadata', 'language', {str}),
            }),
        }


class SpotifyPodcastersShowIE(InfoExtractor):
    IE_NAME = 'spotify:podcasters:show'
    IE_DESC = 'Spotify for Creators shows'
    _VALID_URL = r'https?://(?:podcasters|creators)\.spotify\.com/pod/(?:show|profile)/(?P<id>[^/?#]+)/?(?:$|[?#])'
    _TESTS = [{
        'url': 'https://podcasters.spotify.com/pod/show/thelolpodcast',
        'info_dict': {
            'id': 'thelolpodcast',
            'title': 'The LOL Podcast',
            'description': 'New episodes every WEDNESDAY & SATURDAY!',
        },
        'playlist_mincount': 50,
    }, {
        'url': 'https://creators.spotify.com/pod/profile/thelolpodcast',
        'only_matching': True,
    }]

    @classmethod
    def suitable(cls, url):
        return False if SpotifyPodcastersIE.suitable(url) else super().suitable(url)

    def _playlist_from_state(self, state, show_id):
        entries = []
        for episode in traverse_obj(state, (
            'episodePreview', 'episodes', lambda _, v: v.get('episodeId') and not v.get('isDeleted'),
        )):
            episode_id = episode['episodeId']
            path = traverse_obj(episode, ('shareLinkPath', {str}))
            episode_url = (
                f'https://creators.spotify.com/pod/profile{path}' if path
                else f'https://creators.spotify.com/pod/profile/{show_id}/episodes/{episode_id}')
            entries.append(self.url_result(
                episode_url, SpotifyPodcastersIE, episode_id, episode.get('title')))
        if not entries:
            return None
        return self.playlist_result(
            entries, show_id, **traverse_obj(state, ('station', 'podcastMetadata', {
                'title': ('podcastName', {str}),
                'description': ('podcastDescription', {clean_html}),
            })))

    def _show_title_from_embed(self, spotify_id, show_id):
        if not spotify_id:
            return None
        embed = self._download_webpage(
            f'https://open.spotify.com/embed/show/{spotify_id}',
            show_id, 'Downloading Spotify embed')
        entity = traverse_obj(
            self._search_nextjs_data(embed, show_id),
            ('props', 'pageProps', 'state', 'data', 'entity', {dict})) or {}
        if entity.get('type') == 'episode':
            return entity.get('subtitle')
        return entity.get('name') or entity.get('title')

    def _itunes_rss_url(self, show_id, show_title=None):
        def search(term):
            return self._download_json(
                'https://itunes.apple.com/search', show_id,
                f'Looking up RSS feed for {term}', query={
                    'term': term,
                    'entity': 'podcast',
                    'media': 'podcast',
                    'limit': 5,
                })

        results = traverse_obj(search(show_id), ('results', ..., {dict}))
        if show_title:
            matched = traverse_obj(results, (
                lambda _, v: (v.get('trackName') or '').casefold() == show_title.casefold(),
                'feedUrl', {url_or_none}, any))
            if matched:
                return matched
            if show_title.casefold() != show_id.casefold():
                results = traverse_obj(search(show_title), ('results', ..., {dict}))
                matched = traverse_obj(results, (
                    lambda _, v: (v.get('trackName') or '').casefold() == show_title.casefold(),
                    'feedUrl', {url_or_none}, any))
                if matched:
                    return matched
        return traverse_obj(results, (..., 'feedUrl', {url_or_none}, any))

    def _playlist_from_rss(self, rss_url, show_id):
        doc = self._download_xml(rss_url, show_id, 'Downloading podcast RSS')
        entries = []
        for item in doc.findall('./channel/item'):
            enclosure = item.find('enclosure')
            media_url = url_or_none(enclosure.get('url')) if enclosure is not None else None
            if not media_url:
                continue
            entries.append(self.url_result(
                media_url, ie='Generic', video_id=item.findtext('guid'),
                video_title=item.findtext('title')))
        channel = doc.find('./channel')
        return self.playlist_result(
            entries, show_id,
            title=channel.findtext('title') if channel is not None else None,
            description=clean_html(channel.findtext('description') if channel is not None else None))

    def _real_extract(self, url):
        show_id = self._match_id(url)
        webpage, urlh = self._download_webpage_handle(url, show_id)
        playlist = self._playlist_from_state(self._search_json(
            r'window\.__STATE__\s*=', webpage, 'state', show_id, default=None), show_id)
        if playlist:
            return playlist

        spotify_id = self._search_regex(
            r'open\.spotify\.com/show/([0-9A-Za-z]{22})',
            urlh.url, 'spotify show id', default=None)
        rss_url = self._itunes_rss_url(
            show_id, self._show_title_from_embed(spotify_id, show_id))
        if not rss_url:
            raise ExtractorError(
                'This Spotify for Creators show redirects to the Spotify web player '
                'and no public RSS feed was found', expected=True)
        return self._playlist_from_rss(rss_url, show_id)
