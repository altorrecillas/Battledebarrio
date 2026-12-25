// Nubes volumétricas de los cielos de la costa (lo compila nubes.mjs en WebGL2, sin ventana). Unidades: km y cd/m².
// Ejes: x, y arriba, z = ejes de juego; la cámara está en el centro del mapa. La Tierra es redonda: el sol que recibe cada nube
// depende de dónde está (en el crepúsculo, las lejanas del lado del resplandor siguen al sol cuando aquí ya no).
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D;
uniform sampler3D uRuido;       // R Perlin-Worley, G B A Worley de más a menos grueso
uniform sampler2D uSol;         // (coseno local del sol, altura 0-15 km) -> irradiancia normal (lux) RGB
uniform sampler2D uAmb;         // igual -> radiancia media del cielo (dispersión múltiple)
uniform sampler3D uAire;        // (azimut, elevación, distancia) -> luz del aire entre la cámara y la nube
uniform sampler2D uTrans;       // (elevación, distancia) -> transmitancia RGB
uniform vec3 uSunDir;           // hacia el sol, ejes de juego
uniform vec2 uTam;              // píxeles de la imagen entera
uniform vec2 uOrigen;           // esquina de esta tesela
uniform float uBajo;            // grados bajo el horizonte
uniform vec4 uMapa[2];          // (base, techo, cobertura, extinción 1/km) de las dos capas de volumen
uniform vec4 uForma[2];         // (tamaño de los grupos km, detalle, estirado, semilla)
uniform vec4 uCirro;            // (altura km, espesor óptico máximo, cobertura, rumbo rad)
uniform vec4 uCirro2;           // segunda capa de cirros
uniform vec4 uReparto;          // cobertura según la dirección: (rumbo x, rumbo z, cuánto, distancia km)
uniform vec3 uSuelo;            // radiancia del suelo visto desde arriba
uniform float uLimpio;          // coseno alrededor del sol en el que no hay nubes (1 = nada)
uniform int uMuestras;
out vec4 salida;
const float PI = 3.14159265, R = 6371.0;

float h13(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float h12(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*f*(f*(f*6.-15.)+10.);
  return mix(mix(h12(i), h12(i+vec2(1,0)), f.x), mix(h12(i+vec2(0,1)), h12(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p, int n) { float a = .5, s = 0., w = 0.; for (int i = 0; i < n; i++) { s += a * vn(p); w += a; p = mat2(1.6, 1.2, -1.2, 1.6) * p + 7.13; a *= .52; } return s / w; }
float remap(float v, float a, float b, float c, float d) { return c + (v - a) / (b - a) * (d - c); }

vec3 deLUT(sampler2D t, float mu, float h) {
  float x = sign(mu) * pow(abs(mu), 1. / 2.2) * .5 + .5;
  return textureLod(t, vec2(x, sqrt(clamp(h / 15., 0., 1.))), 0.).rgb;
}
float g(float c, float k) { return (1. - k*k) / (4. * PI * pow(max(1. + k*k - 2.*k*c, 1e-4), 1.5)); }

float gPie = 0.;                 // lo que abarca un píxel a la distancia de la muestra (km): elige el nivel del ruido, que en un bucle no se puede deducir solo
vec4 ruido3(vec3 e, float periodo) { return textureLod(uRuido, e / periodo, max(0., log2(gPie * float(textureSize(uRuido, 0).x) / periodo))); }

float reparto(vec2 xz) {     // más nubes hacia un lado (tierra adentro), menos encima del mapa y sobre el mar
  float d = length(xz);
  float c = dot(xz / max(d, .001), uReparto.xy);
  return uReparto.z * (c * smoothstep(0., uReparto.w, d));
}

float densidad(vec3 p, float h, int k, bool fino) {
  vec4 M = uMapa[k], F = uForma[k];
  float hf = (h - M.x) / (M.y - M.x);
  if (hf <= 0. || hf >= 1.) return 0.;
  vec2 q = p.xz + F.w * 17.3;
  float grupo = fbm(q / F.x + 3.1 * F.w, 3);                               // dónde hay campos de nubes
  float cob = clamp(M.z + reparto(p.xz) + (grupo - .5) * 1.15, 0., 1.);
  if (cob <= .01) return 0.;
  vec3 e = vec3(q.x * F.z, h * 1.0, q.y);
  vec4 n = ruido3(e, F.x * 1.35);
  float celdas = n.r * .72 + (n.g * .625 + n.b * .25 + n.a * .125) * .42;
  // la altura que alcanza cada celda depende de lo compacta que es: bases planas y copas redondas de distinta talla
  float alto = clamp((cob - .22) * 1.5, .16, 1.) * mix(.55, 1.1, smoothstep(.45, .9, celdas));
  float perfil = smoothstep(0., .07, hf) * (1. - smoothstep(alto * .45, alto, hf));
  float d = remap(celdas * (perfil * .72 + .28) , 1. - cob, 1., 0., 1.) * step(.001, perfil) * perfil;
  if (d <= 0.) return 0.;
  if (fino) {
    vec4 m = ruido3(e * vec3(1., 1.15, 1.) + .37 * F.x * .19, F.x * .19);
    vec4 m2 = ruido3(e + .11 * F.x * .047, F.x * .047);
    float w = m.g * .50 + m.b * .32 + m2.g * .34 + m2.b * .18;
    w = mix(w, 1. - w, (1. - smoothstep(.0, .16, hf)) * .55);   // jirones abajo, coliflor arriba
    d = remap(d, w * F.y, 1., 0., 1.);
  }
  return clamp(d * 1.8, 0., 1.);
}

float haciaElSol(vec3 p, float h, int k) {      // profundidad óptica hasta el sol
  float s = 0., t = 0., dt = (uMapa[k].y - uMapa[k].x) * .035, up = uSunDir.y;
  for (int i = 0; i < 9; i++) {
    float tm = t + dt * .5;
    vec3 q = p + uSunDir * tm;
    float hq = h + tm * up + tm * tm / (2. * R);
    s += densidad(q, hq, k, i < 5) * dt;
    t += dt; dt *= 1.55;
  }
  return s * uMapa[k].w;
}

// rayo desde el centro del mapa: altura y coseno local del sol a la distancia t
float altura(vec3 d, float t) { float c2 = 1. - d.y * d.y; return .03 + t * d.y + t * t * c2 / (2. * R); }
float muSol(vec3 d, float t) { return (R * uSunDir.y + t * dot(d, uSunDir)) / (R + altura(d, t)); }
float corte(vec3 d, float H) { float b = d.y, c2 = (1. - b*b) / (2. * R); return c2 < 1e-9 ? (H - .03) / max(b, 1e-6) : (-b + sqrt(max(b*b + 4. * c2 * (H - .03), 0.))) / (2. * c2); }

float uD(float t) { return clamp(log2(max(t, 2.) / 2.) / 8., 0., 1.); }     // 2 … 512 km
float uE(vec3 d) { return sqrt(clamp((degrees(asin(clamp(d.y, -1., 1.))) + 3.) / 93., 0., 1.)); }
vec3 aireEn(vec3 d, float t) {
  float ca = dot(normalize(d.xz + 1e-6), normalize(uSunDir.xz));
  float az = acos(clamp(ca, -1., 1.)) / PI;
  vec3 s = vec3(textureSize(uAire, 0));
  vec3 c = vec3(pow(az, 1. / 1.4), uE(d), uD(t));
  return textureLod(uAire, (c * (s - 1.) + .5) / s, 0.).rgb * smoothstep(0., 2., t);
}
vec3 transEn(vec3 d, float t) { vec2 s = vec2(textureSize(uTrans, 0)); return textureLod(uTrans, (vec2(uE(d), uD(t)) * (s - 1.) + .5) / s, 0.).rgb; }

void capa(vec3 d, int k, float ruido, inout vec3 L, inout float T) {
  vec4 M = uMapa[k];
  if (M.w <= 0. || M.z <= -5.) return;
  float t0 = corte(d, M.x), t1 = min(corte(d, M.y), 260.);
  if (t1 <= t0) return;
  float cs = dot(d, uSunDir);
  float t = t0, paso = max((M.y - M.x) * .035, t0 * .0016);
  t += paso * ruido;
  float libre = 0., hasta = 0.;            // libre: pasos seguidos sin nube; hasta: tramo que se repasa con paso corto tras encontrarla
  for (int i = 0; i < 900; i++) {
    if (t >= t1 || T < .004) break;
    float h = altura(d, t);
    vec3 p = d * t;
    gPie = t * radians(90. + uBajo) / uTam.y;
    float den = densidad(p, h, k, false);
    if (den <= 0.) {
      libre += 1.;
      t += paso * (libre > 2. && t > hasta ? 2. : 1.);
      paso = max(paso, t * .0016);
      continue;
    }
    if (libre > 2. && t > hasta) { hasta = t + paso; t = max(t - paso * 2.5, t0); libre = 0.; continue; }
    libre = 0.;
    den = densidad(p, h, k, true);
    if (den > .001) {
      float mu = muSol(d, t);
      vec3 sol = deLUT(uSol, mu, h), amb = deLUT(uAmb, mu, h);
      float tau = haciaElSol(p, h, k), hf = clamp((h - M.x) / (M.y - M.x), 0., 1.);
      // dispersión múltiple por octavas (Wrenninge): cada rebote ve menos nube y reparte más
      vec3 luz = vec3(0.); float a = 1., b = 1., c = 1.;
      for (int o = 0; o < 5; o++) {
        float fase = mix(g(cs, .82 * c), g(cs, -.22 * c), .28);
        luz += sol * b * fase * exp(-tau * a);
        a *= .42; b *= .62; c *= .55;
      }
      vec3 cielo = amb * mix(.42, 1.15, sqrt(hf)) * 1.0 + uSuelo * (1. - hf) * .55;
      float s = den * M.w;
      float e = exp(-s * paso);
      vec3 S = (luz * 1.45 + cielo) * .985;
      vec3 fuera = aireEn(d, t), tr = transEn(d, t);
      L += T * (1. - e) * (S * tr + fuera);
      T *= e;
    }
    t += paso; paso = max(paso, t * .0016);
  }
}

// Cirros: capa fina con hebras. El dibujo va en la capa (km), estirado según el viento y rizado
float cirro(vec2 q, vec4 C, float s) {
  float a = C.w; q = mat2(cos(a), -sin(a), sin(a), cos(a)) * q + s;
  vec2 w = vec2(fbm(q / 46. + 1.7, 4), fbm(q / 46. + 9.2, 4)) - .5;
  float campo = smoothstep(1. - C.z, 1. - C.z + .34, fbm(q / vec2(120., 70.) + w * .45 + s, 5));
  vec2 r = q + w * 13.;
  float hebra = fbm(r / vec2(26., 2.6), 6), fina = fbm(r / vec2(9., .75) + w * 2.2, 5);
  float v = pow(clamp(hebra * 1.25 - .28, 0., 1.), 1.5) * (.45 + .75 * fina);
  return campo * v * 1.8;
}
void velo(vec3 d, vec4 C, float s, inout vec3 L, inout float T) {
  if (C.y <= 0. || d.y < -.004) return;
  float t = corte(d, C.x);
  if (t > 520.) return;
  float h = altura(d, t), v = cirro(d.xz * t, C, s);
  float cu = clamp((R * d.y + t) / (R + h), .06, 1.);          // coseno de la vista en la capa
  float e = exp(-v * C.y / cu);
  float mu = muSol(d, t), cs = dot(d, uSunDir);
  vec3 sol = deLUT(uSol, mu, h), amb = deLUT(uAmb, mu, h);
  float fase = mix(g(cs, .75), g(cs, 0.), .45);
  vec3 S = sol * fase * 1.15 + amb * .9;
  L += T * (1. - e) * (S * transEn(d, t) + aireEn(d, t));
  T *= e;
}

void main() {
  vec4 acc = vec4(0.);
  for (int m = 0; m < uMuestras; m++) {
    vec2 j = fract(vec2(.7548777, .5698403) * (float(m) + .5));  // mismo reparto en todos los píxeles: al azar, los bordes salían punteados
    vec2 px = uOrigen + floor(gl_FragCoord.xy) + (uMuestras > 1 ? j : vec2(.5));
    float el = radians(90. - px.y / uTam.y * (90. + uBajo));
    float phi = (px.x / uTam.x - .5) * 2. * PI;                 // u = 0,5 + atan2(z, x)/2pi, como three
    vec3 d = vec3(cos(el) * cos(phi), sin(el), cos(el) * sin(phi));
    vec3 L = vec3(0.); float T = 1.;
    if (el > -.0045) {
      float ru = fract(.6180340 * float(m) + .5 / float(uMuestras));
      capa(d, 0, ru, L, T); capa(d, 1, ru, L, T);
      velo(d, uCirro, 3.7, L, T); velo(d, uCirro2, 41.3, L, T);
    }
    acc += vec4(L, T);
  }
  salida = acc / float(uMuestras);
}
