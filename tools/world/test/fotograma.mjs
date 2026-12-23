// El fotograma del juego como imagen, leído de la gráfica. En las pruebas con WebGPU (sin pantalla) el lienzo sale vacío en
// page.screenshot() y en drawImage(): se le pide a three que escriba la salida en una textura y se lee esa.
export async function fotograma(page, { calidad = 0.95, espera = 700 } = {}) {
  const url = await page.evaluate(async (calidad, espera) => {
    const e = window.__BDB_ENGINE, r = e.renderer, c = r.domElement;
    const ruta = performance.getEntriesByType('resource').map((x) => x.name).find((x) => /three_webgpu|three\.webgpu/.test(x));
    const T = await import(ruta); // la misma copia de three que usa el juego
    const rt = new T.RenderTarget(c.width, c.height, { depthBuffer: false });
    r.setOutputRenderTarget(rt);
    try {
      await new Promise((ok) => setTimeout(ok, espera)); // el bucle del juego sigue dibujando
      const px = await r.readRenderTargetPixelsAsync(rt, 0, 0, c.width, c.height);
      const im = new ImageData(new Uint8ClampedArray(px.buffer, px.byteOffset, c.width * c.height * 4), c.width, c.height);
      for (let i = 3; i < im.data.length; i += 4) im.data[i] = 255;
      const k = document.createElement('canvas');
      k.width = c.width; k.height = c.height;
      k.getContext('2d').putImageData(im, 0, 0);
      return k.toDataURL('image/jpeg', calidad);
    } finally {
      r.setOutputRenderTarget(null);
      rt.dispose();
    }
  }, calidad, espera);
  return Buffer.from(url.split(',')[1], 'base64');
}
