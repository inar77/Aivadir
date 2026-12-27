"""Synthetic privacy and request-size checks at the app's public HTTP boundary."""
import asyncio
import unittest
from collections import deque

from fastapi.testclient import TestClient

from api_privacy import MAX_BODY_BYTES
from main import app


class ApiPrivacyTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_application_document_is_private_at_both_addresses(self):
        for path in ('/', '/static/index.html'):
            with self.subTest(path=path):
                result = self.client.get(path)
                self.assertEqual(result.status_code, 200)
                self.assertIn("script-src 'self'", result.headers['content-security-policy'])
                self.assertIn("frame-ancestors 'none'", result.headers['content-security-policy'])
                self.assertEqual(result.headers['cache-control'], 'no-store')
                self.assertEqual(result.headers['referrer-policy'], 'no-referrer')
                self.assertEqual(result.headers['x-content-type-options'], 'nosniff')
                self.assertNotIn('set-cookie', result.headers)

    def test_health_and_api_docs_agree_on_public_endpoints(self):
        health = self.client.get('/api/health')
        self.assertEqual((health.status_code, health.json()), (200, {'status': 'ok'}))
        spec = self.client.get('/openapi.json').json()
        self.assertEqual(spec['info']['title'], 'Aivadir')
        self.assertIn('/api/health', spec['paths'])
        errors = spec['paths']['/api/assessment']['post']['responses']
        self.assertIn('413', errors)
        self.assertEqual(errors['422']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/InvalidInput')
        self.assertEqual(self.client.get('/docs').status_code, 200)

    def test_validation_does_not_repeat_submitted_values_or_keys(self):
        marker = 'fikcyjna-odpowiedz-do-cwiczenia'
        for path, body in [('/api/tasks/line/check', {'choice': marker, marker: 1}),
                           ('/api/plan/summary?today=' + marker, {}),
                           ('/api/assessment', {'answers': marker})]:
            with self.subTest(path=path):
                result = self.client.post(path, json=body)
                self.assertEqual(result.status_code, 422)
                self.assertNotIn(marker, result.text)
                self.assertNotIn('"input"', result.text)
                self.assertIsInstance(result.json()['detail'], list)
                self.assertEqual(result.headers['cache-control'], 'no-store')

    def test_declared_size_boundary_is_exact_in_bytes(self):
        valid = b'{"choice":1}'.ljust(MAX_BODY_BYTES, b' ')
        for body, expected in ((valid, 200), (valid + b' ', 413)):
            with self.subTest(length=len(body)):
                result = self.client.post('/api/tasks/line/check', content=body,
                                          headers={'content-type': 'application/json'})
                self.assertEqual(result.status_code, expected)
                if expected == 200:
                    self.assertTrue(result.json()['correct'])
                else:
                    self.assertIn('512 KiB', result.json()['detail'])
                    self.assertEqual(result.headers['cache-control'], 'no-store')

    def test_asgi_stream_checked_before_json_parsing(self):
        # Feed actual ASGI frames: TestClient's transport can coalesce a generator.
        async def request(parts):
            pending = deque(parts)
            replies = []
            async def receive():
                return {'type': 'http.request', 'body': pending.popleft(), 'more_body': bool(pending)}
            async def send(message):
                replies.append(message)
            scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
                     'method': 'POST', 'scheme': 'http', 'path': '/api/tasks/line/check',
                     'root_path': '', 'query_string': b'', 'headers': [(b'content-type', b'application/json')],
                     'client': ('test', 1), 'server': ('test', 80)}
            await app(scope, receive, send)
            return next(m['status'] for m in replies if m['type'] == 'http.response.start')
        data = b'{"choice":1}'.ljust(MAX_BODY_BYTES, b' ')
        self.assertEqual(asyncio.run(request([data[:20], data[20:]])), 200)
        self.assertEqual(asyncio.run(request([data[:20], data[20:], b' '])), 413)


if __name__ == '__main__':
    unittest.main()
