import puppeteer from 'puppeteer-core';
const flagsets = {
  default: ['--headless=new'],
  vulkan: ['--headless=new','--enable-unsafe-webgpu','--enable-features=Vulkan,VulkanFromANGLE,DefaultANGLEVulkan','--use-angle=vulkan','--ignore-gpu-blocklist'],
  gl: ['--headless=new','--enable-unsafe-webgpu','--use-angle=gl','--ignore-gpu-blocklist','--enable-gpu'],
  glvk: ['--headless=new','--enable-unsafe-webgpu','--use-angle=gl','--ignore-gpu-blocklist','--enable-features=Vulkan','--use-webgpu-adapter=default'],
};
for (const [name, args] of Object.entries(flagsets)) {
  const browser = await puppeteer.launch({ executablePath: '/usr/bin/chromium', args, protocolTimeout: 60000 });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:8765/');
  const r = await page.evaluate(async () => {
    const out = {};
    try {
      const a = navigator.gpu ? await navigator.gpu.requestAdapter({powerPreference:'high-performance'}) : null;
      out.webgpu = a ? (a.info ? `${a.info.vendor} ${a.info.architecture} ${a.info.description}` : 'adapter ok') : (navigator.gpu ? 'no adapter' : 'no navigator.gpu');
    } catch (e) { out.webgpu = 'err ' + e.message; }
    const c = document.createElement('canvas'); const gl = c.getContext('webgl2');
    if (gl) { const ext = gl.getExtension('WEBGL_debug_renderer_info'); out.webgl2 = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'webgl2 ok'; } else out.webgl2 = 'none';
    return out;
  });
  console.log(name, JSON.stringify(r));
  await browser.close();
}
