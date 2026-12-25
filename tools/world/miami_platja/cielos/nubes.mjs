// Dibuja las nubes de un cielo en la gráfica (Chromium sin ventana, WebGL2) y deja los números sin perder nada. Lo llama hace_cielo.py.
//   bash gpu.sh light node tools/world/miami_platja/cielos/nubes.mjs <carpeta de trabajo>
// Entrada: <carpeta>/orden.json (tamaño, uniformes y tablas) y las tablas .f32. Salida: <carpeta>/nubes.f32 (RGBA por filas, de arriba abajo:
// radiancia de las nubes con el aire de delante, y cuánto cielo dejan ver).
import puppeteer from 'puppeteer-core';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const dir = path.resolve(process.argv[2]);
const orden = JSON.parse(fs.readFileSync(path.join(dir, 'orden.json'), 'utf8'));
const glsl = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), 'nubes.glsl'), 'utf8');
const { ancho: W, alto: H } = orden;
const N = 512; // lado de la tesela
const fd = fs.openSync(path.join(dir, 'nubes.f32.tmp'), 'w');
fs.ftruncateSync(fd, W * H * 16);
const srv = http.createServer((q, r) => {
  const u = new URL(q.url, 'http://x');
  if (u.pathname === '/') { r.setHeader('content-type', 'text/html'); return r.end('<!doctype html><canvas id=c></canvas>'); }
  if (u.pathname.startsWith('/t/')) return fs.createReadStream(path.join(dir, path.basename(u.pathname))).pipe(r);
  if (u.pathname !== '/g') { r.statusCode = 404; return r.end(); }
  const [x, y, w, h] = u.searchParams.get('r').split(',').map(Number); // tesela: filas de arriba abajo
  const b = [];
  q.on('data', (c) => b.push(c)).on('end', () => {
    const d = Buffer.concat(b);
    for (let j = 0; j < h; j++) fs.writeSync(fd, d, j * w * 16, w * 16, ((y + j) * W + x) * 16);
    r.end('ok');
  });
});
await new Promise((r) => { srv.listen(0, '127.0.0.1', r); });
const base = `http://127.0.0.1:${srv.address().port}`;
const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 280000,
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-gpu-watchdog'] });
const pag = await nav.newPage();
pag.on('console', (m) => console.log(m.text()));
pag.on('pageerror', (e) => console.log('ERROR', e.message));
await pag.goto(base);
const t0 = Date.now();
const res = await pag.evaluate(async (o, glsl, base, N) => {
  const g = document.getElementById('c').getContext('webgl2', { powerPreference: 'high-performance' });
  if (!g.getExtension('EXT_color_buffer_float')) throw new Error('sin búfer de coma flotante');
  g.getExtension('OES_texture_float_linear');
  const VS = '#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}';
  const prog = (fs) => {
    const p = g.createProgram();
    for (const [t, s] of [[g.VERTEX_SHADER, VS], [g.FRAGMENT_SHADER, '#version 300 es\n' + fs]]) {
      const h = g.createShader(t); g.shaderSource(h, s); g.compileShader(h);
      if (!g.getShaderParameter(h, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(h));
      g.attachShader(p, h);
    }
    g.linkProgram(p);
    if (!g.getProgramParameter(p, g.LINK_STATUS)) throw new Error(g.getProgramInfoLog(p));
    return p;
  };
  // ruido 3D que se repite: Perlin-Worley y tres Worley
  const S = 128;
  const ruido = g.createTexture();
  g.bindTexture(g.TEXTURE_3D, ruido);
  g.texStorage3D(g.TEXTURE_3D, 8, g.RGBA16F, S, S, S);
  for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.REPEAT], [g.TEXTURE_WRAP_T, g.REPEAT], [g.TEXTURE_WRAP_R, g.REPEAT]]) g.texParameteri(g.TEXTURE_3D, k, v);
  const pr = prog(`precision highp float; uniform float z; out vec4 s;
    vec3 h33(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
    float w(vec3 u,float f){vec3 p=u*f,i=floor(p),q=fract(p);float m=9.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)for(int k=-1;k<=1;k++){vec3 o=vec3(x,y,k);vec3 r=o+h33(mod(i+o,f)+3.7)-q;m=min(m,dot(r,r));}return 1.-min(sqrt(m),1.);}
    float gr(vec3 u,float f){vec3 p=u*f,i=floor(p),q=fract(p),t=q*q*q*(q*(q*6.-15.)+10.);float a[8];for(int k=0;k<8;k++){vec3 o=vec3(k&1,(k>>1)&1,(k>>2)&1);a[k]=dot(h33(mod(i+o,f)+11.1)*2.-1.,q-o);}
      return mix(mix(mix(a[0],a[1],t.x),mix(a[2],a[3],t.x),t.y),mix(mix(a[4],a[5],t.x),mix(a[6],a[7],t.x),t.y),t.z);}
    void main(){vec3 u=vec3(gl_FragCoord.xy/${S}.,z);float p=0.,a=.5;for(int o=0;o<5;o++){p+=a*gr(u,4.*exp2(float(o)));a*=.55;}p=clamp(p*1.05+.5,0.,1.);
      float w1=w(u,4.)*.625+w(u,8.)*.25+w(u,16.)*.125,w2=w(u,8.)*.625+w(u,16.)*.25+w(u,32.)*.125,w3=w(u,16.)*.625+w(u,32.)*.25+w(u,48.)*.125;
      s=vec4(clamp((p-(w1-1.)*-.0)*.55+w1*.62-.06,0.,1.),w1,w2,w3);}`);
  const fb = g.createFramebuffer();
  g.bindFramebuffer(g.FRAMEBUFFER, fb);
  g.useProgram(pr); g.viewport(0, 0, S, S);
  for (let i = 0; i < S; i++) {
    g.framebufferTextureLayer(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, ruido, 0, i);
    g.uniform1f(g.getUniformLocation(pr, 'z'), (i + 0.5) / S);
    g.drawArrays(g.TRIANGLES, 0, 3);
  }
  g.generateMipmap(g.TEXTURE_3D);

  const p = prog(glsl);
  g.useProgram(p);
  let un = 0;
  const U = (n) => g.getUniformLocation(p, n);
  const liga = (n, tipo, t) => { g.activeTexture(g.TEXTURE0 + un); g.bindTexture(tipo, t); g.uniform1i(U(n), un++); };
  liga('uRuido', g.TEXTURE_3D, ruido);
  for (const [n, d] of Object.entries(o.tablas)) {
    const f = new Float32Array(await (await fetch(`${base}/t/${d.archivo}`)).arrayBuffer());
    const t = g.createTexture(), tipo = d.tam.length === 3 ? g.TEXTURE_3D : g.TEXTURE_2D;
    g.activeTexture(g.TEXTURE0 + un); g.bindTexture(tipo, t);
    if (d.tam.length === 3) g.texImage3D(tipo, 0, g.RGBA32F, ...d.tam, 0, g.RGBA, g.FLOAT, f);
    else g.texImage2D(tipo, 0, g.RGBA32F, ...d.tam, 0, g.RGBA, g.FLOAT, f);
    for (const k of [g.TEXTURE_MIN_FILTER, g.TEXTURE_MAG_FILTER]) g.texParameteri(tipo, k, g.LINEAR);
    for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T, g.TEXTURE_WRAP_R]) g.texParameteri(tipo, k, g.CLAMP_TO_EDGE);
    g.uniform1i(U(n), un++);
  }
  for (const [n, v] of Object.entries(o.uniformes)) {
    if (Array.isArray(v[0])) g.uniform4fv(U(n), v.flat());
    else if (Array.isArray(v)) g[`uniform${v.length}fv`](U(n), v);
    else g.uniform1f(U(n), v);
  }
  g.uniform2f(U('uTam'), o.ancho, o.alto);
  g.uniform1f(U('uBajo'), o.bajo);
  g.uniform1i(U('uMuestras'), o.muestras);
  const dest = g.createTexture();
  g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, dest);
  g.texStorage2D(g.TEXTURE_2D, 1, g.RGBA32F, N, N);
  g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, dest, 0);
  g.viewport(0, 0, N, N);
  const buf = new Float32Array(N * N * 4);
  const envios = [];
  for (let y = 0; y < o.alto; y += N) {
    for (let x = 0; x < o.ancho; x += N) {
      const w = Math.min(N, o.ancho - x), h = Math.min(N, o.alto - y);
      g.uniform2f(U('uOrigen'), x, y);
      g.drawArrays(g.TRIANGLES, 0, 3);
      g.readPixels(0, 0, w, h, g.RGBA, g.FLOAT, buf);
      envios.push(fetch(`${base}/g?r=${x},${y},${w},${h}`, { method: 'POST', body: buf.slice(0, w * h * 4) }));
      if (envios.length > 6) await envios.shift();
    }
  }
  await Promise.all(envios);
  return g.getError();
}, orden, glsl, base, N);
fs.closeSync(fd);
fs.renameSync(path.join(dir, 'nubes.f32.tmp'), path.join(dir, 'nubes.f32'));
console.log(`nubes ${W}x${H} en ${((Date.now() - t0) / 1000).toFixed(1)} s, error GL ${res}`);
await nav.close();
srv.close();
