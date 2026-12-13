"""Kodi's library query (CLibraryQuery JSON) translated to the other Kodi's JSON-RPC.

The query rules are those of smart playlists, and JSON-RPC filters take the same rules, so a rule
goes to the server as it is. Only fields that mean the same on the server are passed; a query with
any other field, operator or option is refused, as the backend contract asks: a backend applies
every rule of a query or refuses it.
"""
import json


class Unsupported(Exception):
    """The request has something this backend can't apply."""


# Per listed media type, the rule fields passed to the server. Paths, sources, playlists and
# virtual folders name things of this Kodi, so they are left out.
_COMMON = {'title', 'originaltitle', 'plot', 'genre', 'year', 'director', 'actor', 'studio',
           'mpaarating', 'rating', 'userrating', 'votes', 'playcount', 'lastplayed',
           'inprogress', 'dateadded', 'tag'}
FIELDS = {
    'movie': _COMMON | {'plotoutline', 'tagline', 'writers', 'country', 'set', 'top250', 'time',
                        'hastrailer'},
    'tvshow': _COMMON | {'tagline', 'status', 'numepisodes', 'numwatched', 'hastrailer'},
    'episode': _COMMON | {'writers', 'tvshow', 'season', 'episode', 'airdate', 'time'},
}

OPERATORS = {'contains', 'doesnotcontain', 'is', 'isnot', 'startswith', 'endswith',
             'greaterthan', 'lessthan', 'after', 'before', 'inthelast', 'notinthelast', 'true',
             'false', 'between'}

# The sort methods passed to the server; Kodi names them as JSON-RPC does
SORTS = {'label', 'title', 'sorttitle', 'originaltitle', 'year', 'rating', 'userrating', 'votes',
         'top250', 'mpaa', 'studio', 'country', 'genre', 'dateadded', 'lastplayed', 'playcount',
         'time', 'episode', 'season', 'totalepisodes', 'watchedepisodes', 'tvshowtitle',
         'tvshowstatus', 'productioncode', 'random'}


def _filter(node, fields):
    for combination in ('and', 'or'):
        if combination in node:
            return {combination: [_filter(rule, fields) for rule in node[combination]]}
    field, operator = node.get('field'), node.get('operator')
    if field not in fields:
        raise Unsupported(f'field {field}')
    if operator not in OPERATORS:
        raise Unsupported(f'operator {operator}')
    return {'field': field, 'operator': operator, 'value': node.get('value', [])}


def rule(field, value, fields):
    """A rule matching a value, such as the genre of the listed node."""
    if field not in fields:
        raise Unsupported(f'field {field}')
    return {'field': field, 'operator': 'is', 'value': [value]}


def combine(*filters):
    """The filters, all of which apply, as one JSON-RPC filter; None for none."""
    filters = [f for f in filters if f]
    if len(filters) > 1:
        return {'and': filters}
    return filters[0] if filters else None


class Query:
    """A request's query: its rules as a JSON-RPC filter, and the order and limit it asks for."""

    def __init__(self, text, media_type):
        spec = json.loads(text) if text else {}
        if spec.get('group'):
            raise Unsupported('group')
        if spec.get('watchedmode', 0):
            raise Unsupported('watchedmode')
        rules = spec.get('rules')
        self.filter = None
        if rules:
            if media_type not in FIELDS:
                raise Unsupported(f'rules for {media_type}')
            self.filter = _filter(rules, FIELDS[media_type])
        order = spec.get('order', {})
        self.order = order.get('method', '')
        self.descending = order.get('direction') == 'descending'
        self.limit = spec.get('limit', 0)


def sort_of(method, descending):
    """A JSON-RPC sort; None for no order."""
    if not method or method == 'none':
        return None
    if method not in SORTS:
        raise Unsupported(f'sort {method}')
    return {'method': method, 'order': 'descending' if descending else 'ascending'}


def limits_of(start, end, limit):
    """JSON-RPC limits for the page [start, end) of the first `limit` items (end -1 and limit 0
    for all); None for an empty page, which JSON-RPC can't express (an end of 0 means all)."""
    if limit and (end < 0 or end > limit):
        end = limit
    if 0 <= end <= start:
        return None
    limits = {'start': start}
    if end >= 0:
        limits['end'] = end
    return limits
