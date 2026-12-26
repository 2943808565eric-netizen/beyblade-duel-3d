'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

const ROOT = __dirname;
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js':   'application/javascript; charset=utf-8',
  '.css':  'text/css; charset=utf-8',
  '.glb':  'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.json': 'application/json; charset=utf-8',
  '.png':  'image/png',
  '.jpg':  'image/jpeg',
  '.svg':  'image/svg+xml'
};

function createServer() {
  return http.createServer((req, res) => {
    const cleanUrl = decodeURIComponent((req.url || '/').split('?')[0]);
    const relPath = cleanUrl === '/' ? '/beyblade_duel_3d.html' : cleanUrl;
    const fullPath = path.resolve(ROOT, '.' + relPath);
    if (!fullPath.startsWith(ROOT)) {
      res.writeHead(403);
      res.end('Forbidden');
      return;
    }
    fs.readFile(fullPath, (err, data) => {
      if (err) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Not Found: ' + relPath);
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, {
        'Content-Type': MIME[ext] || 'application/octet-stream',
        'Cache-Control': 'no-cache'
      });
      res.end(data);
    });
  });
}

function openBrowser(url) {
  let cmd, args;
  if (process.platform === 'win32') {
    cmd = 'cmd';
    args = ['/c', 'start', '', url];
  } else if (process.platform === 'darwin') {
    cmd = 'open';
    args = [url];
  } else {
    cmd = 'xdg-open';
    args = [url];
  }
  const child = spawn(cmd, args, { stdio: 'ignore', detached: true });
  child.on('error', () => {
    console.log('  (Could not auto-open browser; please open the URL manually.)');
  });
  child.unref();
}

function startOnPort(port) {
  const srv = createServer();
  srv.on('error', (err) => {
    if (err.code === 'EADDRINUSE' && port < 8099) {
      startOnPort(port + 1);
    } else {
      console.error('Server error:', err.message);
      process.exit(1);
    }
  });
  srv.listen(port, '127.0.0.1', () => {
    const url = `http://127.0.0.1:${port}/beyblade_duel_3d.html`;
    console.log(`\n  [Beyblade 3D] Local asset server running at: ${url}`);
    console.log('  Close this window to stop the server.\n');
    if (process.argv.includes('--no-open')) return;
    openBrowser(url);
  });
}

startOnPort(8090);
