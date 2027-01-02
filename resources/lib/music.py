"""Answers Kodi's requests for the other Kodi's music library: its albums and songs, and its
artists, who are people to Kodi. An artist's id is its id on the server marked "artist:"; the other
people are named by their names."""
import kodilibrary

from common import Credited, library_id, set_art, set_ratings, set_total, with_page
from jsonrpc import INVALID_PARAMS, RpcError
from query import Query, Unsupported, combine, limits_of, rule, sort_of

# Per type: the list method and its result key, the details method, its id parameter and its result
# key
METHODS = {
    'album': ('AudioLibrary.GetAlbums', 'albums',
              'AudioLibrary.GetAlbumDetails', 'albumid', 'albumdetails'),
    'song': ('AudioLibrary.GetSongs', 'songs',
             'AudioLibrary.GetSongDetails', 'songid', 'songdetails'),
    'artist': ('AudioLibrary.GetArtists', 'artists',
               'AudioLibrary.GetArtistDetails', 'artistid', 'artistdetails'),
}
# The media types of music; people and roles of these are its artists and their roles
MUSIC_TYPES = ('artist', 'album', 'song')
ARTIST_ID = 'artist:'
# Kodi's roles of album artists and of song artists; the server names the other roles
ALBUM_ARTIST, ARTIST = 'albumartist', 'artist'

# JSON-RPC properties giving the values of category types
CATEGORIES = {'genre': 'genre', 'mood': 'mood', 'style': 'style', 'theme': 'theme'}
# The rule field narrowing a listing to the children of a value node, such as albums of a genre
VALUE_FIELDS = {'genre': 'genre', 'year': 'year'}


def handles(request):
    """Whether a listing is one of the music library."""
    parent = request.getParent()
    return (request.getKind() in MUSIC_TYPES or request.getMediaType() in MUSIC_TYPES or
            bool(parent and parent.getType() in ('album', 'song')))


def owns(media_type, item_id):
    """Whether an item of a type with an id is one of the music library."""
    return media_type in ('album', 'song') or (media_type == 'person' and
                                               item_id.startswith(ARTIST_ID))


def _artist_id(person_id):
    return library_id(person_id[len(ARTIST_ID):])


def server_id(item_id):
    """The server's id of an item Kodi names, an artist's without its mark."""
    return _artist_id(item_id) if item_id.startswith(ARTIST_ID) else library_id(item_id)


def artist_name(client, person_id):
    """The name of an artist, by its id as a person."""
    found = client.call('AudioLibrary.GetArtistDetails', artistid=_artist_id(person_id))
    return found['artistdetails']['label']


def _person(artist_id, name):
    item = kodilibrary.Item(f'{ARTIST_ID}{artist_id}', 'person')
    item.setTitle(name)
    item.setCapabilities([])
    return item


def _credits(entry, fields):
    """(artist id, name, role) of an entry's artists; fields names the properties of the names and
    ids per role."""
    return [(artist_id, name, role)
            for role, (names, ids) in fields.items()
            for name, artist_id in zip(entry.get(names) or [], entry.get(ids) or [])]


def _contributors(entry):
    """(artist id, name, role) of the contributors of a song in roles other than artist, such as
    its composers."""
    return [(c['artistid'], c.get('name', ''), c.get('role', '').lower())
            for c in entry.get('contributors') or []
            if c.get('role', '').lower() not in ('', ARTIST)]


SONG_ARTISTS = {ARTIST: ('artist', 'artistid'), ALBUM_ARTIST: ('albumartist', 'albumartistid')}
ALBUM_ARTISTS = {ALBUM_ARTIST: ('artist', 'artistid')}


def _add_people(item, credits):
    for artist_id, name, role in credits:
        item.addPerson(kodilibrary.PersonLink(f'{ARTIST_ID}{artist_id}', name, role))


def _add_categories(item, entry):
    for field, category_type in CATEGORIES.items():
        for value in entry.get(field) or []:
            item.addCategory(kodilibrary.Category(category_type, value))


def _began(entry):
    return entry.get('releasedate') or (f"{entry['year']:04}" if entry.get('year') else '')


def _item(client, media_type, entry):
    """The item of an album or a song as JSON-RPC gives it."""
    item = kodilibrary.Item(str(entry[METHODS[media_type][3]]), media_type)
    item.setTitle(entry.get('title') or entry.get('label', ''))
    _add_categories(item, entry)
    if _began(entry):
        item.setBegan(_began(entry))
    set_ratings(item, entry)
    if entry.get('userrating'):
        item.setUserRating(entry['userrating'])
    if entry.get('dateadded'):
        item.setAdded(entry['dateadded'])
    item.setProgress(entry.get('playcount', 0), entry.get('lastplayed') or '', 0.0, 0.0)
    ids = {}
    if media_type == 'album':
        _add_people(item, _credits(entry, ALBUM_ARTISTS))
        if entry.get('description'):
            item.setDescription(entry['description'])
        if entry.get('albumlabel'):
            item.addCategory(kodilibrary.Category('recordlabel', entry['albumlabel']))
        if entry.get('albumduration'):
            item.setDuration(entry['albumduration'])
        album = item.getAlbum()
        album.setAlbumType(entry.get('releasetype', ''))
        album.setCompilation(bool(entry.get('compilation')))
        album.setBoxSet(bool(entry.get('isboxset')))
        if entry.get('originaldate'):
            album.setOriginalRelease(entry['originaldate'])
        ids = {'musicbrainz': entry.get('musicbrainzalbumid'),
               'musicbrainzreleasegroup': entry.get('musicbrainzreleasegroupid')}
    else:
        _add_people(item, _credits(entry, SONG_ARTISTS) + _contributors(entry))
        if entry.get('albumid', -1) > 0:
            item.addHolder('album', str(entry['albumid']), entry.get('album', ''),
                           entry.get('track', -1), entry.get('disc', -1))
        if entry.get('duration'):
            item.setDuration(entry['duration'])
        song = item.getSong()
        for field, setter in (('comment', song.setComment), ('lyrics', song.setLyrics)):
            if entry.get(field):
                setter(entry[field])
        if entry.get('bpm'):
            song.setBpm(entry['bpm'])
        ids = {'musicbrainz': entry.get('musicbrainztrackid')}
        if entry.get('file'):
            item.setSource(kodilibrary.Source(entry['file'], 'file'))
    ids = {name: value for name, value in ids.items() if value}
    if ids:
        item.setExternalIds(ids)
    # A song comes with the art of its album and artist ("album.thumb", "artist.fanart", ...)
    set_art(client, item, entry)
    item.setCapabilities(client.features.capabilities(media_type))
    return item


def _artist(client, entry):
    """An artist as the person it is to Kodi, with what the music info dialog shows of it."""
    item = _person(entry['artistid'], entry.get('artist') or entry.get('label', ''))
    if entry.get('sortname'):
        item.setSortTitle(entry['sortname'])
    if entry.get('description'):
        item.setDescription(entry['description'])
    # Born or formed, died or disbanded
    began = entry.get('born') or entry.get('formed')
    ended = entry.get('died') or entry.get('disbanded')
    if began:
        item.setBegan(began)
    if ended:
        item.setEnded(ended)
    person = item.getPerson()
    for field, setter in (('type', person.setKind), ('gender', person.setGender)):
        if entry.get(field):
            setter(entry[field].lower())
    if entry.get('disambiguation'):
        person.setDisambiguation(entry['disambiguation'])
    if entry.get('instrument'):
        person.setInstruments(entry['instrument'])
    _add_categories(item, entry)
    if entry.get('musicbrainzartistid'):
        item.setExternalIds({'musicbrainz': entry['musicbrainzartistid'][0]})
    if entry.get('dateadded'):
        item.setAdded(entry['dateadded'])
    set_art(client, item, entry)
    item.setCapabilities(client.features.capabilities('artist'))
    return item


def _role_title(client, role):
    """The server's name of a role, such as "Composer" for "composer"."""
    roles = client.call('AudioLibrary.GetRoles').get('roles') or []
    title = next((r['title'] for r in roles if r['title'].lower() == role), None)
    if title is None:
        raise Unsupported(f'role {role}')
    return title


def _page(items, request):
    end = request.getEnd()
    return items[request.getStart():end if end >= 0 else None]


def _credited(client, parent, role):
    """The artists credited on an album or a song, in a role or in any, in the order of each
    role."""
    if parent.getType() == 'album':
        if role not in ('', ALBUM_ARTIST):
            raise Unsupported(f'people of an album as {role}')
        entry = client.call('AudioLibrary.GetAlbumDetails', albumid=library_id(parent.getId()),
                            properties=['artist', 'artistid'])['albumdetails']
        credits = _credits(entry, ALBUM_ARTISTS)
    else:
        entry = client.call('AudioLibrary.GetSongDetails', songid=library_id(parent.getId()),
                            properties=['artist', 'artistid', 'albumartist', 'albumartistid',
                                        'contributors'])['songdetails']
        credits = _credits(entry, SONG_ARTISTS) + _contributors(entry)
    orders = {}
    credited = []
    for artist_id, name, each in credits:
        if role and each != role:
            continue
        orders[each] = orders.get(each, -1) + 1
        credited.append(Credited(_person(artist_id, name), each, '', orders[each]))
    return credited


def _artists(client, request, query, sort, limits):
    """The artists, in a role or in any: album artists, song artists, or those of a role of the
    server, such as composers."""
    role = request.getRole()
    params = with_page({'properties': client.features.properties('artist')}, sort, limits)
    if role and query.filter:
        raise Unsupported('artists in a role and a query')
    if query.filter:
        params['filter'] = query.filter
    elif role == ALBUM_ARTIST:
        params['albumartistsonly'] = True
    elif role and role != ARTIST:
        params['filter'] = {'role': _role_title(client, role)}
    found = client.call('AudioLibrary.GetArtists', **params)
    set_total(request, found)
    return [_artist(client, entry) for entry in found.get('artists', [])]


def _narrowed(client, parent, kind):
    """What narrows a listing of albums or songs to those of a node: a filter by the server's id
    of an album or an artist, which takes no rules beside it, or a rule."""
    parent_type, value = parent.getType(), parent.getId()
    if parent_type == 'album' and kind == 'song':
        return {'albumid': library_id(value)}, None
    if parent_type == 'person':
        narrowed = {'artistid': _artist_id(value)} if value.startswith(ARTIST_ID) else \
            {'artist': value}
        role = parent.getRole()
        if role not in ('', ARTIST, ALBUM_ARTIST):
            narrowed['role'] = _role_title(client, role)
        return narrowed, None
    if parent_type == 'category':
        # A value merged from several backends comes by its text; the server has no ids of values
        parent_type, value = parent.getCategoryType(), value or parent.getValue()
    if parent_type in VALUE_FIELDS:
        return None, rule(VALUE_FIELDS[parent_type], value, client.features.rule_fields(kind))
    raise Unsupported(f'{kind}s of a {parent_type}')


def _values(client, request, kind, query, sort, limits):
    """The genres of music, as categories or values, or the roles of its artists."""
    if request.getParent() or query.filter:
        raise Unsupported(f'{kind}s of a node or query')
    if kind == 'role':
        roles = [(r['title'].lower(), r['title'])
                 for r in client.call('AudioLibrary.GetRoles').get('roles') or []]
        items = []
        for role, title in [(ALBUM_ARTIST, 'Album artist')] + roles:
            item = kodilibrary.Item(role, '')
            item.setTitle(title)
            item.setCapabilities([])
            items.append(item)
        return _page(items, request)
    if sort and sort['method'] not in ('label', 'title', 'random'):
        raise Unsupported(f'sort {sort["method"]} of genres')
    found = client.call('AudioLibrary.GetGenres', **with_page({}, sort, limits))
    set_total(request, found)
    if request.getKind() == 'category':
        return [kodilibrary.Category('genre', g['label']) for g in found.get('genres', [])]
    values = []
    for genre in found.get('genres', []):
        item = kodilibrary.Item(genre['label'], 'genre')
        item.setTitle(genre['label'])
        item.setCapabilities([])
        values.append(item)
    return values


def list_items(client, request):
    """The items, people or values of a listing of the music library."""
    kind, parent = request.getKind(), request.getParent()
    if kind == 'category':
        kind = request.getCategoryType()
        if kind != 'genre':
            raise Unsupported(f'category type {kind} of music')
    fields = client.features.rule_fields('artist' if kind == 'person' else kind)
    query = Query(request.getQuery(), fields)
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
    if kind in ('genre', 'role'):
        return _values(client, request, kind, query, sort, limits)
    if kind == 'person':
        if not parent:
            return _artists(client, request, query, sort, limits)
        if parent.getType() not in ('album', 'song') or query.filter:
            raise Unsupported(f'people of music of a {parent.getType()}')
        return _page(_credited(client, parent, request.getRole()), request)
    if kind not in ('album', 'song'):
        raise Unsupported(f'kind {kind} of music')

    params = with_page({'properties': client.features.properties(kind, request.getDetails())},
                       sort, limits)
    narrowed, parent_rule = _narrowed(client, parent, kind) if parent else (None, None)
    if narrowed and query.filter:
        raise Unsupported(f'{kind}s of a {parent.getType()} and a query')
    combined = narrowed or combine(query.filter, parent_rule)
    if combined:
        params['filter'] = combined
    method, key = METHODS[kind][:2]
    found = client.call(method, **params)
    set_total(request, found)
    items = [_item(client, kind, entry) for entry in found.get(key, [])]
    if parent and parent.getType() == 'person':
        # A person's albums and songs, in the role asked for
        role = parent.getRole() or (ALBUM_ARTIST if kind == 'album' else ARTIST)
        return [Credited(item, role, '', -1) for item in items]
    return items


def _entries(client, media_type, ids, properties):
    _, _, method, id_param, key = METHODS[media_type]
    results = client.batch([(method, {id_param: library_id(item_id), 'properties': properties})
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
    """The albums or songs with these ids, those the server has, in one request."""
    if media_type not in ('album', 'song'):
        raise Unsupported(f'ids of {media_type}')
    properties = client.features.properties(media_type, details)
    return [_item(client, media_type, entry)
            for entry in _entries(client, media_type, ids, properties)]


def item_of(client, media_type, item_id, details=()):
    """An album, a song or an artist by id; None if the server doesn't have it."""
    kind = 'artist' if media_type == 'person' else media_type
    try:
        server_id = _artist_id(item_id) if kind == 'artist' else library_id(item_id)
        properties = client.features.item_properties(kind, details)
        entries = _entries(client, kind, [server_id], properties)
    except Unsupported:
        return None
    if not entries:
        return None
    return _artist(client, entries[0]) if kind == 'artist' else _item(client, kind, entries[0])
