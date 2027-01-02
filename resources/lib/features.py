"""What the other Kodi's JSON-RPC API offers, by its version.

Kodi 21 (JSON-RPC 13.5.0) is the oldest server this backend supports. Everything below is what
Kodi 21 has; what came later is declared with the version that added it, and asked of a server only
from that version on.
"""

# The properties every listed item is asked with
PROPERTIES = {
    'movie': ['title', 'sorttitle', 'originaltitle', 'year', 'genre', 'director', 'writer',
              'studio', 'country', 'plot', 'plotoutline', 'tagline', 'mpaa', 'premiered',
              'runtime', 'rating', 'votes', 'set', 'setid', 'top250', 'trailer', 'userrating',
              'playcount', 'lastplayed', 'resume', 'dateadded', 'art', 'file', 'uniqueid'],
    'tvshow': ['title', 'sorttitle', 'originaltitle', 'year', 'genre', 'studio', 'plot', 'mpaa',
               'premiered', 'rating', 'votes', 'userrating', 'playcount', 'lastplayed',
               'dateadded', 'episode', 'watchedepisodes', 'season', 'art', 'uniqueid'],
    'season': ['title', 'season', 'showtitle', 'tvshowid', 'playcount', 'episode',
               'watchedepisodes', 'art'],
    'episode': ['title', 'showtitle', 'tvshowid', 'seasonid', 'season', 'episode', 'plot',
                'firstaired', 'runtime', 'rating', 'votes', 'userrating', 'director', 'writer',
                'productioncode', 'specialsortseason', 'specialsortepisode', 'playcount',
                'lastplayed', 'resume', 'dateadded', 'art', 'file', 'uniqueid'],
    'set': ['title', 'plot', 'playcount', 'art'],
    'musicvideo': ['title', 'artist', 'album', 'track', 'genre', 'year', 'director', 'studio',
                   'plot', 'premiered', 'runtime', 'rating', 'userrating', 'playcount',
                   'lastplayed', 'resume', 'dateadded', 'art', 'file', 'uniqueid'],
    'album': ['title', 'description', 'artist', 'artistid', 'genre', 'theme', 'mood', 'style',
              'albumlabel', 'rating', 'votes', 'userrating', 'year', 'releasedate',
              'originaldate', 'releasetype', 'compilation', 'isboxset', 'albumduration',
              'playcount', 'lastplayed', 'dateadded', 'musicbrainzalbumid',
              'musicbrainzreleasegroupid', 'art'],
    'song': ['title', 'artist', 'artistid', 'albumartist', 'albumartistid', 'album', 'albumid',
             'genre', 'year', 'releasedate', 'track', 'disc', 'duration', 'rating', 'votes',
             'userrating', 'playcount', 'lastplayed', 'dateadded', 'comment', 'bpm',
             'musicbrainztrackid', 'file', 'art'],
    # Artists, the people of music; their name comes with every artist
    'artist': ['sortname', 'description', 'genre', 'mood', 'style', 'instrument', 'born',
               'formed', 'died', 'disbanded', 'type', 'gender', 'disambiguation',
               'musicbrainzartistid', 'dateadded', 'art'],
}
# Properties added later, and the version that added them
ADDED_PROPERTIES = {'tvshow': {'status': (13, 12, 0)}}
# The details Kodi may ask for beyond those, where the server has them, and their properties
DETAILS = {'movie': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag',
                     'streamdetails': 'streamdetails'},
           'tvshow': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag'},
           'episode': {'people': 'cast', 'ratings': 'ratings', 'streamdetails': 'streamdetails'},
           'musicvideo': {'tags': 'tag', 'streamdetails': 'streamdetails'},
           'song': {'people': 'contributors'}}
# What an item asked for on its own also carries, such as for its info dialog
ITEM_PROPERTIES = {'song': ['lyrics']}

# The rule fields of smart playlists a query may use, per listed type. Paths, sources, playlists
# and virtual folders name things of this Kodi, so they are left out.
RULE_FIELDS = {
    'movie': {'title', 'originaltitle', 'plot', 'plotoutline', 'tagline', 'votes', 'rating',
              'userrating', 'time', 'writers', 'playcount', 'lastplayed', 'inprogress', 'genre',
              'country', 'year', 'director', 'actor', 'mpaarating', 'top250', 'studio',
              'hastrailer', 'set', 'tag', 'dateadded'},
    'tvshow': {'title', 'originaltitle', 'plot', 'status', 'votes', 'rating', 'userrating', 'year',
               'genre', 'director', 'actor', 'numepisodes', 'numwatched', 'playcount', 'studio',
               'mpaarating', 'dateadded', 'lastplayed', 'inprogress', 'tag'},
    'episode': {'title', 'tvshow', 'originaltitle', 'plot', 'votes', 'rating', 'userrating', 'time',
                'writers', 'airdate', 'playcount', 'lastplayed', 'inprogress', 'genre', 'year',
                'director', 'actor', 'episode', 'season', 'studio', 'mpaarating', 'dateadded',
                'tag'},
    'musicvideo': {'title', 'genre', 'album', 'year', 'artist', 'playcount', 'lastplayed',
                   'rating', 'userrating', 'time', 'director', 'studio', 'plot', 'tag',
                   'dateadded'},
    'album': {'genre', 'album', 'disctitle', 'totaldiscs', 'isboxset', 'artist', 'albumartist',
              'year', 'originalyear', 'albumduration', 'review', 'themes', 'moods', 'styles',
              'compilation', 'type', 'label', 'rating', 'userrating', 'playcount', 'lastplayed',
              'albumstatus', 'dateadded', 'datemodified', 'datenew'},
    'song': {'genre', 'album', 'disctitle', 'artist', 'albumartist', 'title', 'year',
             'originalyear', 'time', 'tracknumber', 'playcount', 'lastplayed', 'rating',
             'userrating', 'comment', 'moods', 'bpm', 'samplerate', 'bitrate', 'channels',
             'dateadded', 'datemodified', 'datenew'},
    'artist': {'artist', 'genre', 'moods', 'styles', 'instruments', 'biography', 'artisttype',
               'gender', 'disambiguation', 'born', 'bandformed', 'disbanded', 'died', 'role',
               'dateadded', 'datemodified', 'datenew'},
}

# Per type: the method storing its changes, the method's id parameter, and the changes it stores by
# the parameter taking them
_PROGRESS = {'playcount': 'playcount', 'lastplayed': 'lastplayed', 'resume': 'resume'}
_USER_RATING = {'userrating': 'userrating'}
_TITLES = {'title': 'title', 'sorttitle': 'sorttitle'}
SETTERS = {
    'movie': ('VideoLibrary.SetMovieDetails', 'movieid', {**_PROGRESS, **_USER_RATING, **_TITLES}),
    'tvshow': ('VideoLibrary.SetTVShowDetails', 'tvshowid', {**_USER_RATING, **_TITLES}),
    'season': ('VideoLibrary.SetSeasonDetails', 'seasonid', {**_USER_RATING, 'title': 'title'}),
    'episode': ('VideoLibrary.SetEpisodeDetails', 'episodeid',
                {**_PROGRESS, **_USER_RATING, 'title': 'title'}),
    'set': ('VideoLibrary.SetMovieSetDetails', 'setid', {'title': 'title'}),
    'musicvideo': ('VideoLibrary.SetMusicVideoDetails', 'musicvideoid',
                   {**_PROGRESS, **_USER_RATING, 'title': 'title'}),
    'album': ('AudioLibrary.SetAlbumDetails', 'albumid', {**_USER_RATING, 'title': 'title'}),
    'song': ('AudioLibrary.SetSongDetails', 'songid',
             {'playcount': 'playcount', 'lastplayed': 'lastplayed', **_USER_RATING,
              'title': 'title'}),
    'artist': ('AudioLibrary.SetArtistDetails', 'artistid',
               {'title': 'artist', 'sorttitle': 'sortname'}),
}
# Per type with images to choose from: the namespace of its GetAvailableArt and GetAvailableArtTypes
# and their item's id parameter; its setter stores the chosen image
ART = {'movie': ('VideoLibrary', 'movieid'), 'tvshow': ('VideoLibrary', 'tvshowid'),
       'season': ('VideoLibrary', 'seasonid'), 'episode': ('VideoLibrary', 'episodeid'),
       'album': ('AudioLibrary', 'albumid'), 'artist': ('AudioLibrary', 'artistid')}
# The art types the server offers for every item of a type, as its own art dialog does
DEFAULT_ART_TYPES = {'movie': ['poster', 'fanart'], 'tvshow': ['poster', 'fanart', 'banner'],
                     'season': ['poster', 'fanart', 'banner'], 'episode': ['thumb'],
                     'album': ['thumb'], 'artist': ['thumb', 'fanart']}
# Changes stored from a later version on, by their parameter
ADDED_SETTER_PARAMS = {'set': {'sorttitle': (14, 1, 0)}}
# Per type: the method removing an item from the library (its files stay), and its id parameter
REMOVERS = {'movie': ('VideoLibrary.RemoveMovie', 'movieid'),
            'tvshow': ('VideoLibrary.RemoveTVShow', 'tvshowid'),
            'episode': ('VideoLibrary.RemoveEpisode', 'episodeid'),
            'musicvideo': ('VideoLibrary.RemoveMusicVideo', 'musicvideoid')}
# Per type: the method refreshing an item's information, its id parameter, and whether the server
# removes the item and adds it again under a new id
REFRESHERS = {'movie': ('VideoLibrary.RefreshMovie', 'movieid', True),
              'tvshow': ('VideoLibrary.RefreshTVShow', 'tvshowid', False),
              'episode': ('VideoLibrary.RefreshEpisode', 'episodeid', True),
              'musicvideo': ('VideoLibrary.RefreshMusicVideo', 'musicvideoid', True)}
# Refresh methods added later, and the version that added them
ADDED_REFRESHERS = {'album': (('AudioLibrary.RefreshAlbum', 'albumid', False), (13, 7, 0)),
                    'artist': (('AudioLibrary.RefreshArtist', 'artistid', False), (13, 7, 0))}
# The holders marked played or unplayed as a whole, through the items they hold
HOLDER_TYPES = ('tvshow', 'season', 'set')


class Features:
    """What a server of a JSON-RPC version offers."""

    def __init__(self, version):
        self.version = tuple(version)

    def _since(self, added):
        return [name for name, version in added.items() if self.version >= version]

    def properties(self, media_type, details=()):
        """The properties to ask items of a type with, with those of the details asked for."""
        wanted = DETAILS.get(media_type, {})
        return (PROPERTIES[media_type] + self._since(ADDED_PROPERTIES.get(media_type, {})) +
                sorted({wanted[d] for d in details if d in wanted}))

    def item_properties(self, media_type, details=()):
        """The properties to ask an item of a type with on its own."""
        return self.properties(media_type, details) + ITEM_PROPERTIES.get(media_type, [])

    def setter(self, media_type):
        """The method storing the changes of items of a type, its id parameter and the changes it
        stores by their parameters; None if nothing of them is stored."""
        if media_type not in SETTERS:
            return None
        method, id_param, params = SETTERS[media_type]
        added = ADDED_SETTER_PARAMS.get(media_type, {})
        params = {**params, **{name: name for name in self._since(added)}}
        if media_type in ART:
            params['art'] = 'art'
        return method, id_param, params

    def art(self, media_type):
        """The namespace of the methods offering images of items of a type, and their item's id
        parameter; None if there are none to choose from."""
        return ART.get(media_type)

    def default_art_types(self, media_type):
        """The art types every item of a type can have chosen."""
        return DEFAULT_ART_TYPES.get(media_type, [])

    def remover(self, media_type):
        """The method removing an item of a type and its id parameter; None if none can be."""
        return REMOVERS.get(media_type)

    def refresher(self, media_type):
        """The method refreshing an item of a type, its id parameter and whether the item gets a new
        id; None if none can be."""
        if media_type in REFRESHERS:
            return REFRESHERS[media_type]
        refresher, version = ADDED_REFRESHERS.get(media_type, (None, None))
        return refresher if refresher and self.version >= version else None

    def capabilities(self, media_type):
        """The capabilities the items of a type have on this server, of those the add-on
        declares."""
        stored = (self.setter(media_type) or ('', '', {}))[2]
        capabilities = []
        if 'playcount' in stored or media_type in HOLDER_TYPES:
            capabilities.append('progress')
        if 'userrating' in stored:
            capabilities.append('userrating')
        if 'art' in stored:
            capabilities.append('chooseart')
        if 'title' in stored:
            capabilities.append('editdetails')
        if self.refresher(media_type):
            capabilities.append('refresh')
        if self.remover(media_type):
            capabilities.append('delete')
        return capabilities

    def rule_fields(self, media_type):
        """The rule fields a query for items of a type may use."""
        return RULE_FIELDS.get(media_type, set())
