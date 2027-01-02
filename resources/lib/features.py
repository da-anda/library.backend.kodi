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
}
# Properties added later, and the version that added them
ADDED_PROPERTIES = {'tvshow': {'status': (13, 12, 0)}}
# The details Kodi may ask for beyond those, where the server has them, and their properties
DETAILS = {'movie': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag',
                     'streamdetails': 'streamdetails'},
           'tvshow': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag'},
           'episode': {'people': 'cast', 'ratings': 'ratings', 'streamdetails': 'streamdetails'},
           'musicvideo': {'tags': 'tag', 'streamdetails': 'streamdetails'}}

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
}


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

    def rule_fields(self, media_type):
        """The rule fields a query for items of a type may use."""
        return RULE_FIELDS.get(media_type, set())
