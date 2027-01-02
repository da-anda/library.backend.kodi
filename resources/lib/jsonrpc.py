"""A small client for the JSON-RPC API of another Kodi, over HTTP."""
import base64
import json
import urllib.error
import urllib.parse
import urllib.request

from features import Features

TIMEOUT = 10
# JSON-RPC's code for invalid parameters, which Kodi also answers for an id it doesn't have
INVALID_PARAMS = -32602


class Unreachable(Exception):
    """The server didn't answer, or refused the credentials."""


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(f'{message} ({code})')
        self.code = code


class Client:
    def __init__(self, host, port, username='', password=''):
        self.host = host
        self.port = port
        self.auth = ''
        if username:
            token = base64.b64encode(f'{username}:{password}'.encode()).decode()
            self.auth = f'Basic {token}'
        self.base = f'http://{host}:{port}/'
        self._features = None

    def _post(self, payload):
        if not self.host:
            raise Unreachable('no host set')
        request = urllib.request.Request(f'http://{self.host}:{self.port}/jsonrpc',
                                         json.dumps(payload).encode(),
                                         {'Content-Type': 'application/json'})
        if self.auth:
            request.add_header('Authorization', self.auth)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.loads(response.read().decode('utf-8'))
        except (OSError, ValueError) as e:
            # URLError, HTTPError (401 for wrong credentials) and timeouts are OSErrors
            raise Unreachable(str(e)) from e

    def call(self, method, **params):
        """The result of one method call; raises RpcError for an error answer."""
        answer = self._post({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
        if 'error' in answer:
            raise RpcError(answer['error'].get('code'), answer['error'].get('message', ''))
        return answer.get('result')

    def batch(self, calls):
        """The results of several (method, params) calls in one request, in their order; an
        RpcError in place of a call that failed."""
        if not calls:
            return []
        answers = self._post([{'jsonrpc': '2.0', 'id': i, 'method': method, 'params': params}
                              for i, (method, params) in enumerate(calls)])
        by_id = {answer.get('id'): answer for answer in answers}
        results = []
        for i in range(len(calls)):
            answer = by_id.get(i, {'error': {'code': None, 'message': 'no answer'}})
            if 'error' in answer:
                results.append(RpcError(answer['error'].get('code'),
                                        answer['error'].get('message', '')))
            else:
                results.append(answer.get('result'))
        return results

    @property
    def features(self):
        """What the server's JSON-RPC version offers, asked once."""
        if self._features is None:
            found = self.call('JSONRPC.Version')['version']
            self._features = Features((found['major'], found['minor'], found['patch']))
        return self._features

    def ping(self):
        try:
            return self.call('JSONRPC.Ping') == 'pong'
        except (Unreachable, RpcError):
            return False

    def image_url(self, url):
        """The path, relative to the server, its web server serves an image of its library under;
        its library gives art as image://... URLs. Kodi reaches it through describeAccess()."""
        if not url:
            return ''
        return f'image/{urllib.parse.quote(url, safe="")}'

    def image_source(self, path):
        """The server's URL of an image image_url() gave; other URLs as they are."""
        if path.startswith('image/'):
            return urllib.parse.unquote(path[len('image/'):])
        return path

    def headers(self):
        """The headers every request of Kodi to the server needs."""
        return {'Authorization': self.auth} if self.auth else {}

    def file_url(self, path):
        """The URL the server's web server serves one of its files under, with the headers it needs
        as Kodi's protocol options. A stack becomes a stack of such URLs."""
        if path.startswith('stack://'):
            parts = [p.replace(',,', ',') for p in path[len('stack://'):].split(' , ')]
            return 'stack://' + ' , '.join(self.file_url(p).replace(',', ',,') for p in parts)
        url = f'{self.base}vfs/{urllib.parse.quote(path, safe="")}'
        if self.auth:
            url += f'|Authorization={urllib.parse.quote(self.auth, safe="")}'
        return url
