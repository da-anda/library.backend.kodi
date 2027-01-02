"""A library backend showing the video and music library of another Kodi, read through its
JSON-RPC API.

It answers what maps onto JSON-RPC's filters, sorts and limits and refuses the rest, and writes
the play state of movies, episodes, music videos and songs back to the other Kodi. They play from
the other Kodi's web server (/vfs/), and its art is given relative to it (/image/), so the
credentials only go to Kodi through describeAccess() and resolveSource().
"""
import os
import re
import sys
import threading
import time

import kodilibrary
import xbmc
import xbmcaddon
import xbmcvfs

ADDON = xbmcaddon.Addon()
sys.path.insert(0, os.path.join(xbmcvfs.translatePath(ADDON.getAddonInfo('path')), 'resources',
                                'lib'))

from jsonrpc import Client, RpcError, Unreachable  # noqa: E402
from features import HOLDER_TYPES  # noqa: E402
from listing import METHODS as VIDEO_METHODS  # noqa: E402
from listing import answer, held_items, item_of, replacement_of  # noqa: E402
from music import METHODS as MUSIC_METHODS  # noqa: E402
from music import server_id  # noqa: E402
from notifications import change_of, read  # noqa: E402

CONTENT_TYPES = ('movies', 'tvshows', 'musicvideos', 'music')
# The content type Kodi's media types belong to; the settings turn content types on and off
CONTENT_OF = {'movie': 'movies', 'set': 'movies', 'tvshow': 'tvshows', 'season': 'tvshows',
              'episode': 'tvshows', 'musicvideo': 'musicvideos', 'artist': 'music',
              'album': 'music', 'song': 'music'}
# Per type: the details method, its id parameter and its result key
METHODS_OF = {kind: (method, id_param, key)
              for kind, (_, _, method, id_param, key) in {**VIDEO_METHODS, **MUSIC_METHODS}.items()}
# How often it checks whether the server can be reached, in seconds
CHECK_INTERVAL = 60
# For how long the server's notifications of items the backend stored are left out, in seconds
OWN_WRITE_SECONDS = 10
# How long a refresh is followed, and how often it is checked, in seconds
REFRESH_SECONDS, REFRESH_CHECK = 120, 2
# The holders whose counts change with an item: the details method, its id parameter and result
# key, and the property and type of each holder
HOLDERS = {'episode': ('VideoLibrary.GetEpisodeDetails', 'episodeid', 'episodedetails',
                       {'seasonid': 'season', 'tvshowid': 'tvshow'}),
           'song': ('AudioLibrary.GetSongDetails', 'songid', 'songdetails', {'albumid': 'album'})}


def log(message, level=xbmc.LOGINFO):
    xbmc.log(f'[library.backend.kodi] {message}', level)


def read_settings():
    addon = xbmcaddon.Addon()
    return {'host': addon.getSetting('host').strip(), 'port': addon.getSettingInt('port') or 8080,
            'username': addon.getSetting('username'), 'password': addon.getSetting('password'),
            'notification_port': addon.getSettingInt('notification_port') or 9090,
            'content': {t for t in CONTENT_TYPES if addon.getSettingBool(f'content_{t}')}}


def instance_of(settings):
    """The instance id of a configured server: its address and the user."""
    name = f'{settings["host"]}-{settings["port"]}' if settings['host'] else 'unconfigured'
    if settings['username']:
        name += f'.{settings["username"]}'
    return re.sub(r'[^a-z0-9._-]', '-', name.lower())[:64]


class Backend(kodilibrary.Backend):
    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        self.own_writes = {}
        self.online = True
        self.configure()

    def configure(self):
        self.settings = read_settings()
        self.client = Client(**{k: v for k, v in self.settings.items()
                                if k not in ('content', 'notification_port')})

    def serves(self, kind, of=''):
        """Whether the settings let it serve items of a kind; listings of a content type turned
        off are empty, so Kodi takes it as having none."""
        content = CONTENT_OF.get(kind) or CONTENT_OF.get(of)
        return not content or content in self.settings['content']

    def set_online(self, online):
        if online == self.online:
            return
        self.online = online
        log(f'server {"reachable" if online else "unreachable"}')
        self.notifyState(online)
        if online:
            # Kodi learns again what there is; the server may have changed meanwhile
            for content_type in CONTENT_TYPES:
                self.notifyContentChanged(content_type)

    def check(self):
        self.set_online(self.client.ping())

    def own_writes_of(self, references, seconds=OWN_WRITE_SECONDS):
        """Remembers items it is about to store, whose notifications from the server it leaves
        out for a while."""
        with self.lock:
            until = time.monotonic() + seconds
            for reference in references:
                self.own_writes[(reference.getType(), reference.getId())] = until

    def is_own_write(self, media_type, item_id):
        with self.lock:
            return time.monotonic() < self.own_writes.get((media_type, item_id), 0)

    def _call(self, function, *args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Unreachable as e:
            log(f'server unreachable: {e}', xbmc.LOGWARNING)
            self.set_online(False)
            raise RuntimeError(f'server unreachable: {e}') from e

    def list(self, request):
        if not self.serves(request.getKind(), request.getMediaType()):
            log(f'list {request.getKind()} of {request.getMediaType()}: turned off', xbmc.LOGDEBUG)
            return
        result = self._call(answer, self.client, request)
        parent = request.getParent()
        log(f'list {request.getKind()} of {request.getMediaType()}, parent '
            f'{parent.getType() + "/" + parent.getId() if parent else None}, '
            f'query {request.getQuery()!r}, sort {request.getSort().getField()!r}, '
            f'page {request.getStart()}..{request.getEnd()}, ids {request.getIds()}: {result}',
            xbmc.LOGDEBUG)

    def getItem(self, request):
        reference = request.getReference()
        if not self.serves(reference.getType()):
            return
        item = self._call(item_of, self.client, reference.getType(), reference.getId(),
                          request.getDetails())
        if item:
            request.setItem(item)

    def describeAccess(self, request):
        # Art is given relative to the server, so the credentials stay out of Kodi's art URLs
        request.setBaseUrl(self.client.base)
        request.setHeaders(self.client.headers())

    def resolveSource(self, request):
        # The source id is the file's path on the server, which its web server serves
        path = request.getSourceId()
        if not path.startswith('stack://'):
            # The file as the server reaches it, such as on a share Kodi reaches too
            direct = kodilibrary.PlaybackOption(path)
            direct.setPlayMethod('directpath')
            request.addPlaybackOption(direct)
        url = self.client.file_url(path)
        request.addPlaybackOption(kodilibrary.PlaybackOption(url))
        reference = request.getReference()
        log(f'resolve {reference.getType()}/{reference.getId()}: '
            f'{url.split("|")[0] if "stack://" not in url else url[:80]}')

    def update(self, reference, changes):
        media_type, item_id = reference.getType(), reference.getId()
        kind = 'artist' if media_type == 'person' else media_type
        if kind in HOLDER_TYPES and changes.hasPlayCount():
            self._mark(reference, changes)
            return
        setter = self.client.features.setter(kind)
        if not setter:
            raise RuntimeError(f'nothing of a {media_type} is stored')
        method, id_param, stored = setter
        wanted = {}
        if changes.hasPlayCount():
            wanted['playcount'] = changes.getPlayCount()
        if changes.hasLastPlayed():
            # W3C to the "YYYY-MM-DD HH:MM:SS" JSON-RPC takes; empty clears it
            wanted['lastplayed'] = changes.getLastPlayed()[:19].replace('T', ' ')
        if changes.hasResumePoint() and 'resume' in stored:
            wanted['resume'] = {'position': changes.getResumePosition(),
                                'total': changes.getResumeTotal()}
        progress = bool(wanted)
        if changes.hasUserRating():
            wanted['userrating'] = changes.getUserRating()
        if changes.hasTitle():
            wanted['title'] = changes.getTitle()
        if changes.hasSortTitle():
            wanted['sorttitle'] = changes.getSortTitle()
        art_types = changes.getArtTypes()
        if art_types:
            # The server's own URLs; an empty image removes it
            wanted['art'] = {art_type: self.client.image_source(changes.getArt(art_type)) or None
                             for art_type in art_types}
        refused = sorted(set(wanted) - set(stored))
        if refused:
            raise RuntimeError(f'the server stores no {", ".join(refused)} of a {media_type}')
        params = {id_param: server_id(item_id)}
        params.update((stored[change], value) for change, value in wanted.items())
        aspects = [aspect for aspect, changed in (
            ('progress', progress), ('userrating', 'userrating' in wanted),
            ('chooseart', 'art' in wanted),
            ('editdetails', 'title' in wanted or 'sorttitle' in wanted)) if changed]
        self.own_writes_of([reference])
        self._call(self.client.call, method, **params)
        # The backend reports what it stored, with the holders whose counts change with it; the
        # server notifies only those listening to its TCP port
        holders = self.holders_of(media_type, params[id_param]) if progress else []
        self.notifyChanged([reference] + holders, aspects)


    def _mark(self, reference, changes):
        """Marks a TV show, season or set played or unplayed as a whole (declared as holders in
        addon.xml): every episode or movie in it, in one request, with its resume point reset as
        Kodi does when it marks its own items. They are reported with the holder."""
        held, between = self._call(held_items, self.client, reference.getType(),
                                   reference.getId())
        values = {'playcount': changes.getPlayCount(), 'resume': {'position': 0, 'total': 0}}
        if changes.hasLastPlayed():
            values['lastplayed'] = changes.getLastPlayed()[:19].replace('T', ' ')
        references = [kodilibrary.Reference(t, str(i)) for t, i in held + between]
        self.own_writes_of(references)
        calls = []
        for media_type, item_id in held:
            method, id_param, _ = self.client.features.setter(media_type)
            calls.append((method, {id_param: item_id, **values}))
        failed = next((r for r in self._call(self.client.batch, calls)
                       if isinstance(r, RpcError)), None)
        if failed:
            raise failed
        log(f'update {reference.getType()}/{reference.getId()}: '
            f'{"played" if changes.getPlayCount() > 0 else "unplayed"}, {len(held)} items')
        self.notifyChanged([reference] + [r for r in references
                                          if (r.getType(), r.getId()) !=
                                          (reference.getType(), reference.getId())],
                           ['progress'])

    def remove(self, reference):
        media_type = reference.getType()
        remover = self.client.features.remover(media_type)
        if not remover:
            raise RuntimeError(f'a {media_type} can\'t be removed')
        method, id_param = remover
        item_id = server_id(reference.getId())
        holders = self.holders_of(media_type, item_id)
        self.own_writes_of([reference])
        self._call(self.client.call, method, **{id_param: item_id})
        log(f'remove {media_type}/{item_id}')
        self.notifyRemoved([reference])
        if holders:
            # Their counts changed
            self.notifyChanged(holders)

    def holders_of(self, media_type, item_id):
        """The holders whose counts change with an item, such as an episode's season and show."""
        if media_type not in HOLDERS:
            return []
        method, id_param, key, holders = HOLDERS[media_type]
        try:
            entry = self._call(self.client.call, method,
                               **{id_param: item_id, 'properties': sorted(holders)})[key]
        except RpcError:
            return []
        return [kodilibrary.Reference(holder_type, str(entry[field]))
                for field, holder_type in holders.items() if entry.get(field, -1) > 0]

    def _art_item(self, reference):
        """The method namespace and the item parameter of the server's images of an item."""
        kind = 'artist' if reference.getType() == 'person' else reference.getType()
        art = self.client.features.art(kind)
        if not art:
            raise RuntimeError(f'no images of a {reference.getType()} to choose from')
        namespace, id_param = art
        return namespace, {id_param: server_id(reference.getId())}

    def listArtTypes(self, request):
        """The type's default art types, those the item has, then those the server has images of
        that the item doesn't use, as the server's own art dialog lists them."""
        reference = request.getReference()
        namespace, item = self._art_item(reference)
        kind = 'artist' if reference.getType() == 'person' else reference.getType()
        method, id_param, key = METHODS_OF[kind]
        details, available = self._call(self.client.batch, [
            (method, {id_param: item[id_param], 'properties': ['art']}),
            (f'{namespace}.GetAvailableArtTypes', {'item': item})])
        art_types = list(self.client.features.default_art_types(kind))
        if not isinstance(details, RpcError):
            # Without the art of its holders, such as "tvshow.poster" of an episode
            art_types += [art_type for art_type, url in (details[key].get('art') or {}).items()
                          if url and '.' not in art_type]
        if not isinstance(available, RpcError):
            art_types += available.get('availablearttypes') or []
        art_types = list(dict.fromkeys(art_types))
        for art_type in art_types:
            request.addArtType(art_type)
        log(f'art types of {reference.getType()}/{reference.getId()}: {art_types}')

    def listArt(self, request):
        namespace, item = self._art_item(request.getReference())
        found = self._call(self.client.call, f'{namespace}.GetAvailableArt', item=item,
                           arttype=request.getArtType())
        images = found.get('availableart') or []
        for image in images:
            request.addImage(self.client.image_url(image['url']))
        log(f'art {request.getArtType()} of {request.getReference().getType()}/'
            f'{request.getReference().getId()}: {len(images)} images')


    def refresh(self, reference):
        media_type = reference.getType()
        kind = 'artist' if media_type == 'person' else media_type
        refresher = self.client.features.refresher(kind)
        if not refresher:
            raise RuntimeError(f'a {media_type} can\'t be refreshed')
        method, id_param, replaced = refresher
        item_id = server_id(reference.getId())
        before = self._details(kind, item_id)
        if before is None:
            raise RuntimeError(f'no {media_type} {reference.getId()} on the server')
        self.own_writes_of([reference], REFRESH_SECONDS)
        self._call(self.client.call, method, **{id_param: item_id})
        log(f'refresh {media_type}/{reference.getId()}')
        threading.Thread(target=self.follow_refresh,
                         args=(reference, kind, item_id, before, replaced, xbmc.Monitor()),
                         daemon=True).start()

    def _details(self, kind, item_id):
        """The details of an item as the server has them; None if it has no such item."""
        method, id_param, key = METHODS_OF[kind]
        try:
            return self._call(self.client.call, method, **{
                id_param: item_id, 'properties': self.client.features.item_properties(kind)})[key]
        except RpcError:
            return None

    def follow_refresh(self, reference, kind, item_id, before, replaced, monitor):
        """Reports a refresh the server does in the background once it is done: the item changed,
        or the item the server added in its place (a movie, episode or music video gets a new
        id). If the item is gone without one, Kodi lists its content type again."""
        for _ in range(REFRESH_SECONDS // REFRESH_CHECK):
            if monitor.waitForAbort(REFRESH_CHECK):
                return
            try:
                now = self._details(kind, item_id)
                if now is None and replaced:
                    new_id = replacement_of(self.client, kind, before)
                    if new_id:
                        log(f'refreshed {reference.getType()}/{reference.getId()}: now {new_id}')
                        self.notifyReplaced([(reference,
                                              kodilibrary.Reference(reference.getType(), new_id))])
                        return
                elif now is not None and now != before:
                    self.notifyChanged([reference])
                    return
            except RuntimeError as e:
                log(f'refresh of {reference.getType()}/{reference.getId()}: {e}', xbmc.LOGWARNING)
                return
        if self._details(kind, item_id) is None:
            self.notifyContentChanged(CONTENT_OF[kind])

class Notifications:
    """Tells Kodi what the server notifies over its TCP port: added, changed and removed items, and
    finished scans. Connects again when the connection ends or the settings change."""

    def __init__(self, backend, monitor):
        self.backend = backend
        self.monitor = monitor
        self.restart = threading.Event()
        self.warned = False

    def stopped(self):
        return self.monitor.abortRequested() or self.restart.is_set()

    def connected(self):
        log('listening to the server\'s notifications')
        self.warned = False

    def run(self):
        while not self.monitor.abortRequested():
            self.restart.clear()
            settings = self.backend.settings
            if settings['host']:
                try:
                    for message in read(settings['host'], settings['notification_port'],
                                        self.stopped, self.connected):
                        self.handle(message)
                except OSError as e:
                    # Without them, changes made on the server reach Kodi only when it asks again
                    log(f'can\'t listen to the server\'s notifications: {e}',
                        xbmc.LOGDEBUG if self.warned else xbmc.LOGWARNING)
                    self.warned = True
            if self.monitor.waitForAbort(1 if self.restart.is_set() else CHECK_INTERVAL):
                break

    def handle(self, message):
        backend = self.backend
        change = change_of(message)
        if not change:
            return
        if change[0] == 'content':
            for content_type in change[1]:
                if content_type in backend.settings['content']:
                    backend.notifyContentChanged(content_type)
            return
        what, media_type, item_id, played = change
        if not backend.serves(media_type) or backend.is_own_write(media_type, item_id):
            return
        log(f'server: {what} {media_type}/{item_id}', xbmc.LOGDEBUG)
        reference = kodilibrary.Reference(media_type, item_id)
        if what == 'added':
            backend.notifyAdded([reference])
        elif what == 'removed':
            backend.notifyRemoved([reference])
        else:
            holders = backend.holders_of(media_type, server_id(item_id)) if played else []
            backend.notifyChanged([reference] + holders, ['progress'] if played else [])

class Settings(xbmc.Monitor):
    def __init__(self, backend):
        super().__init__()
        self.backend = backend
        self.notifications = Notifications(backend, self)

    def onSettingsChanged(self):
        before = instance_of(self.backend.settings)
        self.backend.configure()
        # The address or the credentials may have changed
        self.backend.notifyAccessChanged()
        instance = instance_of(self.backend.settings)
        if instance != before:
            # Another server is another instance; Kodi takes it as online until told otherwise
            if not kodilibrary.register(self.backend, instance):
                log(f'could not register as {instance}', xbmc.LOGERROR)
            self.backend.online = True
        for content_type in CONTENT_TYPES:
            self.backend.notifyContentChanged(content_type)
        self.backend.check()
        self.notifications.restart.set()


def watch(backend, monitor):
    while not monitor.waitForAbort(CHECK_INTERVAL):
        backend.check()


backend = Backend()
settings = Settings(backend)
if kodilibrary.register(backend, instance_of(backend.settings)):
    log(f'serving {instance_of(backend.settings)}')
    backend.check()
    threading.Thread(target=watch, args=(backend, settings), daemon=True).start()
    threading.Thread(target=settings.notifications.run, daemon=True).start()
    backend.serve()
else:
    log('could not register', xbmc.LOGERROR)
