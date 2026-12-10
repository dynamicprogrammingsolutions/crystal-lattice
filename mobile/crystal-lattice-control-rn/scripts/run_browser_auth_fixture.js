#!/usr/bin/env node

const http = require('node:http');

const host = process.env.CLC_BROWSER_AUTH_FIXTURE_HOST || '0.0.0.0';
const port = Number(process.env.CLC_BROWSER_AUTH_FIXTURE_PORT || '8765');
const manualCompletion =
  process.env.CLC_BROWSER_AUTH_FIXTURE_MANUAL_COMPLETION === '1';
const acceptedPorts = new Set(['1455', '1457']);

function escapeAttribute(value) {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('"', '&quot;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
}

const server = http.createServer((request, response) => {
  const requestURL = new URL(request.url || '/', `http://${host}:${port}`);
  if (request.method !== 'GET' || requestURL.pathname !== '/authorize') {
    response.writeHead(404, {
      'Cache-Control': 'no-store',
      'Content-Length': '0',
    });
    response.end();
    return;
  }
  const redirectValue = requestURL.searchParams.get('redirect_uri');
  let redirect;
  try {
    redirect = redirectValue ? new URL(redirectValue) : null;
  } catch {
    redirect = null;
  }
  if (
    !redirect ||
    redirect.protocol !== 'http:' ||
    redirect.hostname !== 'localhost' ||
    !acceptedPorts.has(redirect.port) ||
    redirect.pathname !== '/auth/callback' ||
    redirect.search ||
    redirect.hash
  ) {
    response.writeHead(400, {
      'Cache-Control': 'no-store',
      'Content-Length': '0',
    });
    response.end();
    return;
  }
  redirect.searchParams.set('code', 'physical-device-code-canary');
  redirect.searchParams.set('state', 'physical-device-state-canary');
  if (manualCompletion) {
    const body = [
      '<!doctype html>',
      '<html lang="en">',
      '<meta charset="utf-8">',
      '<meta name="viewport" content="width=device-width, initial-scale=1">',
      '<title>Browser authentication fixture</title>',
      '<style>',
      'body{font:17px -apple-system,sans-serif;margin:32px;line-height:1.4}',
      'a{display:inline-block;padding:12px 18px;border-radius:10px;',
      'background:#2563eb;color:white;text-decoration:none}',
      '</style>',
      '<h1>Browser authentication test</h1>',
      '<p>Leave this page open while testing app and device lifecycle changes.</p>',
      `<a href="${escapeAttribute(redirect.toString())}">Complete sign-in</a>`,
      '</html>',
    ].join('');
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Content-Security-Policy':
        "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
      'Cache-Control': 'no-store',
      'Content-Length': String(Buffer.byteLength(body)),
    });
    response.end(body);
    return;
  }
  response.writeHead(302, {
    Location: redirect.toString(),
    'Cache-Control': 'no-store',
    'Content-Length': '0',
  });
  response.end();
});

server.listen(port, host, () => {
  process.stdout.write(
    `Browser-auth fixture ready: http://${host}:${port}/authorize\n`
  );
});

function close() {
  server.close(() => process.exit(0));
}

process.on('SIGINT', close);
process.on('SIGTERM', close);
