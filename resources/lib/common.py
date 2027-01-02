"""What the listings of the video and the music library share."""
from collections import namedtuple

from query import Unsupported

# A node of a listing between people and items, with the person's link to the item
Credited = namedtuple('Credited', 'item role label position')


def library_id(value):
    """A library id of the server; the ids this backend gives are its ids as text."""
    try:
        return int(value)
    except ValueError:
        raise Unsupported(f'id {value}') from None


def _votes(value):
    try:
        return int(str(value).replace(',', ''))
    except ValueError:
        return 0


def set_ratings(item, entry):
    ratings = entry.get('ratings')
    if ratings:
        default = next((name for name, r in ratings.items() if r.get('default')),
                       next(iter(ratings)))
        for name, r in ratings.items():
            item.setRating(name, r.get('rating', 0.0), r.get('votes', 0), name == default)
    elif entry.get('rating'):
        item.setRating('default', entry['rating'], _votes(entry.get('votes', 0)), True)


def set_art(client, item, entry):
    """The art of an entry, relative to the server; with the art of the items holding it, such as
    "tvshow.poster" of an episode."""
    art = {art_type: client.image_url(url) for art_type, url in entry.get('art', {}).items()
           if url}
    if art:
        item.setArt(art)


def set_total(request, found):
    """The total JSON-RPC counts of a listing, without its page."""
    total = (found.get('limits') or {}).get('total')
    if total is not None:
        request.setTotal(total)


def with_page(params, sort, limits):
    if sort:
        params['sort'] = sort
    if limits:
        params['limits'] = limits
    return params
