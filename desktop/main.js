// MAIDRUN desktop wrapper (Electron)
const { app, BrowserWindow, Menu, session, dialog } = require('electron');
const path = require('path');
const fs = require('fs');

app.setName('MAIDRUN');
const SMOKE = process.env.MAIDRUN_SMOKE; // optional: path to write a screenshot, then quit

// Scale the 800x400 game (plus its 2px border) to fit the window, keeping the aspect ratio.
const FIT_CSS = [
  'html, body { margin:0 !important; padding:0 !important; width:100vw; height:100vh; overflow:hidden !important; }',
  'body { display:flex !important; align-items:center !important; justify-content:center !important; }',
  '#gameContainer { transform-origin:center center; flex:none; }',
  'canvas#game { max-width:none !important; max-height:none !important; }'
].join('\n');
const FIT_JS = '(' + function () {
  var c = document.getElementById('gameContainer');
  if (!c || window.__maidrunFit) return;
  window.__maidrunFit = true;
  function fit() {
    var w = c.offsetWidth || 804, h = c.offsetHeight || 404;
    var s = Math.min(window.innerWidth / w, window.innerHeight / h);
    c.style.transform = 'scale(' + s + ')';
  }
  window.addEventListener('resize', fit);
  fit();
}.toString() + ')();';

function createWindow() {
  Menu.setApplicationMenu(null);
  const win = new BrowserWindow({
    width: 1280,
    height: 720,
    minWidth: 640,
    minHeight: 360,
    useContentSize: true,
    backgroundColor: '#0d1117',
    title: 'MAIDRUN',
    autoHideMenuBar: true,
    show: !SMOKE,
    webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false }
  });
  win.setMenuBarVisibility(false);

  win.webContents.on('before-input-event', (event, input) => {
    if (input.type === 'keyDown' && input.key === 'F11') {
      win.setFullScreen(!win.isFullScreen());
      event.preventDefault();
    }
  });
  // Never navigate away from the game or open new windows.
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('file:')) e.preventDefault(); });
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));

  win.webContents.on('dom-ready', () => {
    win.webContents.insertCSS(FIT_CSS);
    win.webContents.executeJavaScript(FIT_JS).catch(() => {});
  });

  if (SMOKE) {
    const failed = [];
    session.defaultSession.webRequest.onErrorOccurred((d) => failed.push(d.url + ' ' + d.error));
    win.webContents.on('console-message', (...a) => {
      const m = a[0] && a[0].message !== undefined ? a[0].message : a[2];
      console.log('[page]', m);
    });
    win.webContents.on('did-finish-load', () => {
      setTimeout(async () => {
        try {
          const info = await win.webContents.executeJavaScript(
            'JSON.stringify({title: document.title, w: innerWidth, h: innerHeight, transform: (document.getElementById("gameContainer")||{}).style ? document.getElementById("gameContainer").style.transform : null, resources: performance.getEntriesByType("resource").map(function(r){return r.name.split("/").pop()})})');
          console.log('[smoke] page', info);
          console.log('[smoke] failed requests', JSON.stringify(failed));
          const img = await win.webContents.capturePage();
          fs.writeFileSync(SMOKE, img.toPNG());
          console.log('[smoke] screenshot', SMOKE, img.getSize().width + 'x' + img.getSize().height);
        } catch (e) {
          console.error('[smoke] error', e);
          process.exitCode = 1;
        }
        app.quit();
      }, 4000);
    });
  }

  win.loadFile(path.join(__dirname, '..', 'game', 'index.html'));
  return win;
}

// Self-update from GitHub Releases (AzriallSNR/maidrun) for the NSIS installer and the AppImage.
// The Windows portable exe and the Linux tar.gz cannot update themselves, so they skip the check.
function canAutoUpdate() {
  if (SMOKE || !app.isPackaged) return false;
  if (process.platform === 'win32') return !process.env.PORTABLE_EXECUTABLE_DIR; // portable build: no updates
  if (process.platform === 'linux') return !!process.env.APPIMAGE; // only the AppImage updates
  return false;
}

function setupAutoUpdate(win) {
  if (!canAutoUpdate()) return;
  let autoUpdater;
  try {
    ({ autoUpdater } = require('electron-updater'));
  } catch (e) {
    return;
  }
  autoUpdater.logger = null;
  autoUpdater.autoDownload = true;
  autoUpdater.autoInstallOnAppQuit = true; // choosing "Later" installs on the next quit
  // Offline, rate-limited or any other failure: stay quiet and just play.
  autoUpdater.on('error', () => {});
  autoUpdater.on('update-downloaded', (info) => {
    const opts = {
      type: 'info',
      buttons: ['Restart now', 'Later'],
      defaultId: 0,
      cancelId: 1,
      title: 'MAIDRUN update ready',
      message: 'MAIDRUN ' + (info && info.version ? info.version : 'update') + ' is ready.',
      detail: 'Restart now to install it, or choose Later and it will install the next time you quit.'
    };
    const parent = win && !win.isDestroyed() ? win : undefined;
    (parent ? dialog.showMessageBox(parent, opts) : dialog.showMessageBox(opts))
      .then((r) => { if (r.response === 0) autoUpdater.quitAndInstall(); })
      .catch(() => {});
  });
  autoUpdater.checkForUpdates().catch(() => {});
}

app.whenReady().then(() => {
  const win = createWindow();
  setTimeout(() => setupAutoUpdate(win), 3000);
});
app.on('window-all-closed', () => app.quit());
