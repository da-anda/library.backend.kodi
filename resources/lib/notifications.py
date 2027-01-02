"""The other Kodi's notifications, read from its JSON-RPC TCP port (9090 unless its advanced
settings name another), which it offers with "Allow remote control from applications on other
systems". The HTTP API sends none."""
import json
import socket

from music import ARTIST_ID

# The media types the server names in its notifications, as this backend's types
TYPES = {'movie': 'movie', 'tvshow': 'tvshow', 'season': 'season', 'episode': 'episode',
         'set': 'set', 'musicvideo': 'musicvideo', 'album': 'album', 'song': 'song',
         'artist': 'person'}
# The content types whose libraries a namespace's scans, cleans and refreshes change
CONTENT_TYPES = {'VideoLibrary': ('movies', 'tvshows', 'musicvideos'), 'AudioLibrary': ('music',)}


def messages(chunks):
    """The JSON messages of a stream that sends them one after another, from its chunks of bytes."""
    decoder = json.JSONDecoder()
    buffer = ''
    for chunk in chunks:
        buffer += chunk.decode('utf-8', errors='replace')
        while True:
            buffer = buffer.lstrip()
            if not buffer:
                break
            try:
                message, end = decoder.raw_decode(buffer)
            except ValueError:
                # The rest of the message is yet to come
                break
            buffer = buffer[end:]
            yield message


def read(host, port, stopped, connected, timeout=1.0):
    """The messages the server sends, until stopped() or the connection ends; calls connected()
    once connected. Raises OSError if the server can't be reached."""
    with socket.create_connection((host, port), timeout=10) as connection:
        connection.settimeout(timeout)
        connected()

        def chunks():
            while not stopped():
                try:
                    chunk = connection.recv(65536)
                except socket.timeout:
                    continue
                if not chunk:
                    return
                yield chunk
        yield from messages(chunks())


def change_of(message):
    """What a notification tells about the library: ("added" | "changed" | "removed", media type,
    id, whether the play count changed), ("content", content types) for a scan, clean or refresh,
    or None."""
    method = message.get('method', '')
    namespace, _, event = method.partition('.')
    if namespace not in CONTENT_TYPES:
        return None
    if event in ('OnScanFinished', 'OnCleanFinished', 'OnRefresh'):
        return 'content', CONTENT_TYPES[namespace]
    data = (message.get('params') or {}).get('data') or {}
    # Kodi names the item in "item"; its schema has its fields in the data itself
    item = data.get('item') or data
    media_type = TYPES.get(item.get('type'))
    if not media_type or 'id' not in item:
        return None
    item_id = str(item['id'])
    if media_type == 'person':
        item_id = f'{ARTIST_ID}{item_id}'
    if event == 'OnRemove':
        return 'removed', media_type, item_id, False
    if event == 'OnUpdate':
        return ('added' if data.get('added') else 'changed', media_type, item_id,
                'playcount' in data)
    return None
