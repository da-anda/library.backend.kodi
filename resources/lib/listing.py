"""Answers Kodi's listing and item requests from the other Kodi's video library."""
from collections import namedtuple

import kodilibrary
import xbmc

from jsonrpc import INVALID_PARAMS, RpcError
from query import FIELDS, Query, Unsupported, combine, limits_of, rule, sort_of

# Per type: the list method and its result key, the details method, its id parameter and its result
# key
METHODS = {
    'movie': ('VideoLibrary.GetMovies', 'movies',
              'VideoLibrary.GetMovieDetails', 'movieid', 'moviedetails'),
    'tvshow': ('VideoLibrary.GetTVShows', 'tvshows',
               'VideoLibrary.GetTVShowDetails', 'tvshowid', 'tvshowdetails'),
    'season': ('VideoLibrary.GetSeasons', 'seasons',
               'VideoLibrary.GetSeasonDetails', 'seasonid', 'seasondetails'),
    'episode': ('VideoLibrary.GetEpisodes', 'episodes',
                'VideoLibrary.GetEpisodeDetails', 'episodeid', 'episodedetails'),
    'set': ('VideoLibrary.GetMovieSets', 'sets',
            'VideoLibrary.GetMovieSetDetails', 'setid', 'setdetails'),
}
ITEM_TYPES = ('movie', 'tvshow', 'season', 'episode')
# Values listed by name: the method listing them, and its result key
VALUE_METHODS = {'genre': ('VideoLibrary.GetGenres', 'genres'),
                 'tag': ('VideoLibrary.GetTags', 'tags')}

# The properties every item is asked with
PROPERTIES = {
    'movie': ['title', 'sorttitle', 'originaltitle', 'year', 'genre', 'director', 'writer',
              'studio', 'country', 'plot', 'plotoutline', 'tagline', 'mpaa', 'premiered',
              'runtime', 'rating', 'votes', 'set', 'setid', 'top250', 'trailer', 'userrating',
              'playcount', 'lastplayed', 'resume', 'dateadded', 'art', 'file', 'uniqueid'],
    'tvshow': ['title', 'sorttitle', 'originaltitle', 'year', 'genre', 'studio', 'plot', 'mpaa',
               'premiered', 'status', 'rating', 'votes', 'userrating', 'playcount', 'lastplayed',
               'dateadded', 'episode', 'watchedepisodes', 'season', 'art', 'uniqueid'],
    'season': ['title', 'season', 'showtitle', 'tvshowid', 'playcount', 'episode',
               'watchedepisodes', 'art'],
    'episode': ['title', 'showtitle', 'tvshowid', 'seasonid', 'season', 'episode', 'plot',
                'firstaired', 'runtime', 'rating', 'votes', 'userrating', 'director', 'writer',
                'productioncode', 'specialsortseason', 'specialsortepisode', 'playcount',
                'lastplayed', 'resume', 'dateadded', 'art', 'file', 'uniqueid'],
    'set': ['title', 'plot', 'playcount', 'art'],
}
# The details Kodi may ask for beyond those, where the server has them, and their JSON-RPC
# properties
DETAILS = {'movie': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag',
                     'streamdetails': 'streamdetails'},
           'tvshow': {'people': 'cast', 'ratings': 'ratings', 'tags': 'tag'},
           'episode': {'people': 'cast', 'ratings': 'ratings', 'streamdetails': 'streamdetails'}}

# The rule field narrowing a listing to the children of a value node, such as movies of a genre
VALUE_FIELDS = {'genre': 'genre', 'tag': 'tag', 'year': 'year', 'studio': 'studio',
                'country': 'country'}
# The rule field narrowing a listing to a person's items in a role
ROLE_FIELDS = {'actor': 'actor', 'director': 'director', 'writer': 'writers'}

# The properties naming the people of a role, per type where JSON-RPC has them; a TV show's
# directors and writers are those of its episodes, which it doesn't give
CREDITS = {'movie': {'actor': 'cast', 'director': 'director', 'writer': 'writer'},
           'tvshow': {'actor': 'cast'},
           'episode': {'actor': 'cast', 'director': 'director', 'writer': 'writer'},
           'musicvideo': {'director': 'director'}}

# A node of a listing between people and items, with the person's link to the item
Credited = namedtuple('Credited', 'item role label position')

# JSON-RPC properties and the item setters they go to
TEXTS = {'sorttitle': 'setSortTitle', 'originaltitle': 'setOriginalTitle',
         'plot': 'setDescription', 'dateadded': 'setAdded'}
# JSON-RPC properties naming people, and their role
PEOPLE = {'director': 'director', 'writer': 'writer'}
# JSON-RPC properties giving the values of category types; the server has no ids for them
CATEGORIES = {'genre': 'genre', 'studio': 'studio', 'country': 'country'}


def _id(value):
    """A library id of the server; the ids this backend gives are its ids as text."""
    try:
        return int(value)
    except ValueError:
        raise Unsupported(f'id {value}') from None


def _properties(media_type, details):
    wanted = DETAILS.get(media_type, {})
    return PROPERTIES[media_type] + sorted({wanted[d] for d in details if d in wanted})


def _votes(value):
    try:
        return int(str(value).replace(',', ''))
    except ValueError:
        return 0


def _set_ratings(item, entry):
    ratings = entry.get('ratings')
    if ratings:
        default = next((name for name, r in ratings.items() if r.get('default')),
                       next(iter(ratings)))
        for name, r in ratings.items():
            item.setRating(name, r.get('rating', 0.0), r.get('votes', 0), name == default)
    elif entry.get('rating'):
        item.setRating('default', entry['rating'], _votes(entry.get('votes', 0)), True)


def _add_streams(item, streams):
    for video in streams.get('video', []):
        item.addVideoStream(xbmc.VideoStreamDetail(
            video.get('width', 0), video.get('height', 0), video.get('aspect', 0.0),
            video.get('duration', 0), video.get('codec', ''), video.get('stereomode', ''),
            video.get('language', ''), video.get('hdrtype', '')))
    for audio in streams.get('audio', []):
        item.addAudioStream(xbmc.AudioStreamDetail(audio.get('channels', -1),
                                                  audio.get('codec', ''),
                                                  audio.get('language', '')))
    for subtitle in streams.get('subtitle', []):
        item.addSubtitleStream(xbmc.SubtitleStreamDetail(subtitle.get('language', '')))


def _kind_of(path):
    """The source kind of a file of the server, by its name."""
    lower = path.lower()
    if lower.endswith(('.iso', '.img')):
        return 'discimage'
    if lower.endswith(('video_ts.ifo', 'index.bdmv')):
        return 'discfolder'
    return 'file'


def _began(media_type, entry):
    """When an item began: its premiere or first airing, else its year."""
    date = entry.get('firstaired' if media_type == 'episode' else 'premiered') or ''
    if date:
        return date[:10]
    return f"{entry['year']:04}" if entry.get('year') else ''


def _add_holders(item, media_type, entry):
    """The items holding an entry: an episode's season and show, a season's show, a movie's set."""
    if media_type == 'episode':
        if entry.get('seasonid', -1) >= 0:
            item.addHolder('season', str(entry['seasonid']), '', entry.get('episode', -1),
                           entry.get('season', -1))
        if entry.get('tvshowid', -1) >= 0:
            item.addHolder('tvshow', str(entry['tvshowid']), entry.get('showtitle', ''),
                           entry.get('episode', -1), entry.get('season', -1))
    elif media_type == 'season' and entry.get('tvshowid', -1) >= 0:
        item.addHolder('tvshow', str(entry['tvshowid']), entry.get('showtitle', ''),
                       entry.get('season', -1))
    elif media_type == 'movie' and entry.get('setid'):
        item.addHolder('set', str(entry['setid']), entry.get('set', ''))


def _add_type_metadata(item, media_type, entry):
    if entry.get('mpaa'):
        # Kodi keeps one rating, without its system
        item.addContentRating(entry['mpaa'])
    if media_type == 'movie':
        movie = item.getMovie()
        movie.setTagline(entry.get('tagline', ''))
        movie.setOutline(entry.get('plotoutline', ''))
        movie.setTop250(entry.get('top250', 0))
        movie.setTrailer(entry.get('trailer', ''))
    elif media_type == 'tvshow':
        show = item.getTvShow()
        show.setStatus(entry.get('status', ''))
    elif media_type == 'episode':
        episode = item.getEpisode()
        episode.setProductionCode(entry.get('productioncode', ''))
        if entry.get('specialsortseason', -1) >= 0:
            episode.setAirsBefore(entry['specialsortseason'], entry.get('specialsortepisode', -1))


def _item(client, media_type, entry):
    """The item of a movie, TV show, season, episode or set as JSON-RPC gives it."""
    item = kodilibrary.Item(str(entry[METHODS[media_type][3]]), media_type)
    item.setTitle(entry.get('title') or entry.get('label', ''))
    for field, setter in TEXTS.items():
        if entry.get(field):
            getattr(item, setter)(entry[field])
    if _began(media_type, entry):
        item.setBegan(_began(media_type, entry))
    if entry.get('tag'):
        item.setTags(entry['tag'])
    for category_type, field in CATEGORIES.items():
        for value in entry.get(field) or []:
            item.addCategory(kodilibrary.Category(category_type, value))
    _add_holders(item, media_type, entry)
    _add_type_metadata(item, media_type, entry)
    # A TV show's "season" and "episode" are its numbers of seasons and episodes
    if media_type in ('tvshow', 'season'):
        item.setHasLinks('item', entry.get('episode', 0), entry.get('watchedepisodes', 0))
    if media_type == 'tvshow':
        item.setHasLinks('child', entry.get('season', 0))
    if entry.get('runtime'):
        item.setDuration(entry['runtime'])
    _set_ratings(item, entry)
    if entry.get('userrating'):
        item.setUserRating(entry['userrating'])
    resume = entry.get('resume') or {}
    item.setProgress(entry.get('playcount', 0), entry.get('lastplayed') or '',
                     resume.get('position', 0.0), resume.get('total', 0.0))
    for order, actor in enumerate(entry.get('cast') or []):
        person = kodilibrary.PersonLink(actor['name'], actor['name'], 'actor')
        person.setCharacter(actor.get('role', ''))
        person.setOrder(actor.get('order', order))
        if actor.get('thumbnail'):
            person.setThumb(client.image_url(actor['thumbnail']))
        item.addPerson(person)
    for field, role in PEOPLE.items():
        for name in entry.get(field) or []:
            item.addPerson(kodilibrary.PersonLink(name, name, role))
    if entry.get('uniqueid'):
        item.setExternalIds(entry['uniqueid'])
    if entry.get('file'):
        item.setSource(kodilibrary.Source(entry['file'], _kind_of(entry['file'])))
    if entry.get('streamdetails'):
        _add_streams(item, entry['streamdetails'])
    # Episodes and seasons come with the art of their show and season ("tvshow.poster", ...)
    art = {art_type: client.image_url(url) for art_type, url in entry.get('art', {}).items()
           if url}
    if art:
        item.setArt(art)
    return item


def _value_item(name, kind, thumb=''):
    """A genre, tag or person; they store nothing."""
    item = kodilibrary.Item(name, kind)
    item.setTitle(name)
    item.setCapabilities([])
    if thumb:
        item.setArt({'thumb': thumb})
    return item


def _credits_of(entry, credits, role):
    """The people of an entry in a role, or in any, once per role, in the order of the role: by
    name, with their thumbnail, the character an actor plays, and the position."""
    found = []
    for each, field in credits.items():
        if role and each != role:
            continue
        for order, person in enumerate(entry.get(field) or []):
            if isinstance(person, dict):
                name, thumb = person.get('name', ''), person.get('thumbnail', '')
                character, order = person.get('role', ''), person.get('order', order)
            else:
                name, thumb, character = person, '', ''
            if name:
                found.append((name, thumb, each, character if each == 'actor' else '', order))
    return found


def _credited(client, request, of):
    """The people credited on an item, from its details."""
    parent = request.getParent()
    credits = CREDITS.get(parent.getType(), {})
    role = request.getRole()
    if role and role not in credits:
        raise Unsupported(f'people of a {parent.getType()} as {role}')
    entries = items_entries(client, parent.getType(), [parent.getId()],
                            sorted(set(credits.values())))
    return [Credited(_value_item(name, 'person', thumb=client.image_url(thumb) if thumb else ''),
                     each, character, order)
            for entry in entries
            for name, thumb, each, character, order in _credits_of(entry, credits, role)]


def _parent_filter(client, parent, media_type):
    """The rule narrowing a listing to the children of a value node or set."""
    fields = FIELDS.get(media_type, set())
    kind, value = parent.getType(), parent.getId()
    if kind == 'category':
        # A value merged from several backends comes by its text; the server has no ids of values
        kind, value = parent.getCategoryType(), value or parent.getValue()
    if kind in VALUE_FIELDS:
        return rule(VALUE_FIELDS[kind], value, fields)
    if kind == 'person':
        role = parent.getRole()
        if role:
            if role not in ROLE_FIELDS:
                raise Unsupported(f'items of a person as {role}')
            return rule(ROLE_FIELDS[role], value, fields)
        return {'or': [rule(field, value, fields) for field in ROLE_FIELDS.values()
                       if field in fields]}
    if kind == 'set':
        found = client.call('VideoLibrary.GetMovieSetDetails', setid=_id(value),
                            properties=['title'])
        return rule('set', found['setdetails']['title'], fields)
    raise Unsupported(f'parent {kind}')


def _set_total(request, found):
    """The total JSON-RPC counts of a listing, without its page."""
    total = (found.get('limits') or {}).get('total')
    if total is not None:
        request.setTotal(total)


def _with_page(params, sort, limits):
    if sort:
        params['sort'] = sort
    if limits:
        params['limits'] = limits
    return params


def _list(client, request):
    kind, of, parent = request.getKind(), request.getMediaType(), request.getParent()
    # Of the category types, JSON-RPC lists genres only
    category = kind == 'category'
    if category:
        kind = request.getCategoryType()
        if kind != 'genre':
            raise Unsupported(f'category type {kind}')
    query = Query(request.getQuery(), kind)
    method, descending = request.getSort().getField(), request.getSort().isDescending()
    if not method or method == 'none':
        method, descending = query.order, query.descending
    sort = sort_of(method, descending)
    start, end = request.getStart(), request.getEnd()
    limits = limits_of(start, end, query.limit)

    ids = request.getIds()
    if ids:
        # Kodi asks for items by id to list them again; it sends nothing else with them
        if parent or query.filter or sort or start or end >= 0 or query.limit:
            raise Unsupported('ids with other conditions')
        return items_of(client, kind, ids, request.getDetails())
    if limits is None:
        return []

    if kind in VALUE_METHODS or kind == 'set':
        if parent or query.filter:
            raise Unsupported(f'{kind}s of a node or query')
        if sort and sort['method'] not in ('label', 'title', 'random'):
            raise Unsupported(f'sort {sort["method"]} of {kind}s')
        if kind == 'set':
            if of != 'movie':
                raise Unsupported(f'sets of {of}')
            params = _with_page({'properties': PROPERTIES['set']}, sort, limits)
            found = client.call(METHODS['set'][0], **params)
            _set_total(request, found)
            return [_item(client, 'set', entry) for entry in found.get('sets', [])]
        if of not in ('movie', 'tvshow'):
            raise Unsupported(f'{kind}s of {of}')
        method, key = VALUE_METHODS[kind]
        found = client.call(method, **_with_page({'type': of}, sort, limits))
        _set_total(request, found)
        if category:
            return [kodilibrary.Category(kind, value['label']) for value in found.get(key, [])]
        return [_value_item(value['label'], kind) for value in found.get(key, [])]

    # JSON-RPC has a listing of people of an item only; people, roles and years of a media type
    # would need endpoints of their own
    if kind == 'person' and parent and parent.getType() in CREDITS and not query.filter:
        return _credited(client, request, of)

    if kind not in ITEM_TYPES:
        raise Unsupported(f'kind {kind}')
    properties = _properties(kind, request.getDetails())
    # A person's items come with the person's link to each of them
    person = parent if parent and parent.getType() == 'person' else None
    if person:
        properties = sorted(set(properties) | set(CREDITS.get(kind, {}).values()))
    params = _with_page({'properties': properties}, sort, limits)
    filters = [query.filter]
    parent_type = parent.getType() if parent else None
    if parent_type == 'tvshow' and kind == 'episode' and not request.isRecursive():
        raise Unsupported('episodes directly below a tvshow')
    if parent_type == 'tvshow' and kind in ('season', 'episode'):
        params['tvshowid'] = _id(parent.getId())
    elif parent_type == 'season' and kind == 'episode':
        season = client.call('VideoLibrary.GetSeasonDetails', seasonid=_id(parent.getId()),
                             properties=['season', 'tvshowid'])['seasondetails']
        params['tvshowid'] = season['tvshowid']
        params['season'] = season['season']
    elif parent:
        filters.append(_parent_filter(client, parent, kind))
    combined = combine(*filters)
    if combined:
        # GetSeasons takes no filter; Query and rule() refuse rules for seasons before this
        params['filter'] = combined
    method, key = METHODS[kind][:2]
    found = client.call(method, **params)
    _set_total(request, found)
    if person:
        # Once per role the person has on the item
        return [Credited(_item(client, kind, entry), each, character, order)
                for entry in found.get(key, [])
                for name, _, each, character, order in _credits_of(
                    entry, CREDITS.get(kind, {}), person.getRole())
                if name == person.getId()]
    return [_item(client, kind, entry) for entry in found.get(key, [])]


def answer(client, request):
    """Adds the request's items to it, or refuses it. Returns a short description for the log."""
    try:
        items = _list(client, request)
    except Unsupported as e:
        request.refuse()
        return f'refused: {e}'
    for item in items:
        if isinstance(item, kodilibrary.Category):
            request.addCategory(item)
        elif isinstance(item, Credited):
            request.addCredited(item.item, item.role, item.label, item.position)
        else:
            request.addItem(item)
    return f'{len(items)} items'


def items_entries(client, media_type, ids, properties):
    """The entries JSON-RPC gives of the items of a type with these ids, with these properties."""
    if media_type not in METHODS:
        raise Unsupported(f'ids of {media_type}')
    _, _, method, id_param, key = METHODS[media_type]
    results = client.batch([(method, {id_param: _id(item_id), 'properties': properties})
                            for item_id in ids])
    entries = []
    for result in results:
        if isinstance(result, RpcError):
            if result.code == INVALID_PARAMS:
                continue
            raise result
        entries.append(result[key])
    return entries


def items_of(client, media_type, ids, details=()):
    """The items of a type with these ids, those the server has, in one request."""
    return [_item(client, media_type, entry)
            for entry in items_entries(client, media_type, ids, _properties(media_type, details))]


def item_of(client, media_type, item_id, details=()):
    """The item of a type with an id; None if the server doesn't have it."""
    if media_type == 'person':
        # Kodi names people by their name
        return _value_item(item_id, 'person')
    if media_type not in METHODS:
        return None
    _, _, method, id_param, key = METHODS[media_type]
    try:
        found = client.call(method, **{id_param: _id(item_id),
                                       'properties': _properties(media_type, details)})
    except Unsupported:
        return None
    except RpcError as e:
        if e.code == INVALID_PARAMS:
            return None
        raise
    return _item(client, media_type, found[key])
