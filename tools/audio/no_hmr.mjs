// Keeps a page under test stable while other agents edit the project: the Vite client gets an inert HMR socket
// (never opens, never closes), so no 'full-reload' reaches the page. Modules are still served fresh at load time.
export async function freezeViteHmr(page) {
  await page.evaluateOnNewDocument(() => {
    const WS = window.WebSocket;
    const Patched = function (url, protocols) {
      if (/vite-(hmr|ping)/.test([].concat(protocols || []).join(','))) {
        return Object.assign(new EventTarget(), {
          url: String(url), protocol: '', readyState: 0, CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3,
          send() {}, close() {},
        });
      }
      return new WS(url, protocols);
    };
    Patched.prototype = WS.prototype;
    Object.assign(Patched, { CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
    window.WebSocket = Patched;
  });
}
