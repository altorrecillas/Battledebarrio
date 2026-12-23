# Battle de Barrio — Documento de diseño

Shooter en primera persona, rápido y moderno, del género "militar arcade" (al estilo de los grandes AAA del género), **100 % original**: nombres, mapas, armas, personajes, música y estética propios. Se juega en el navegador con Three.js (WebGPU, con fallback a WebGL2).

## Fantasía y tono
Dos cuadrillas se disputan un barrio mediterráneo/latino ficticio, **Barrio Las Flores**. Es una guerra urbana en calles estrechas, plazas, azoteas y patios interiores. El tono es serio en lo visual (realismo AAA) y tiene un toque de humor de barrio en los textos y en los detalles: pintadas, carteles de verbena, tendederos, bares con terraza.

- Equipo A — **LOS LOBOS** (equipo del jugador). Color identificativo: azul cobalto (brazaletes, marcadores).
- Equipo B — **LOS CUERVOS**. Color identificativo: naranja/rojo óxido.

## Dirección de arte
- **Hora del día**: tarde dorada (sol bajo a unos 20–25°, cálido, sombras largas), con cielo despejado y algo de calima/neblina en la distancia.
- **Gradación de color**: luces cálidas, sombras ligeramente frías (teal), contraste filmico (AgX/ACES), bloom suave, viñeta sutil, grano de película muy leve.
- **Materiales**: PBR realista. Fachadas de estuco desconchado en ocre, terracota, rosa palo, azul claro y blanco roto; zócalos de piedra; ladrillo visto; tejas árabes; persianas de madera y de lamas metálicas; adoquín y asfalto parcheado; bordillos de granito; grafitis, carteles y suciedad (decals).
- **Vida ambiental**: ropa tendida, macetas, cables entre fachadas, farolas, palomas, polvo en suspensión a contraluz, papeles en el suelo, aires acondicionados que gotean.
- **Referencia de calidad**: shooters AAA actuales. Densidad de detalle alta, nada de geometría desnuda ni texturas planas.

## Mapa 1: "Calle del Sol" (TDM 6v6)
Tamaño jugable aproximado: 140 × 100 m. Diseño clásico de **tres carriles** con spawns enfrentados:
- **Spawn A (Lobos)**: un aparcamiento/descampado junto a una obra con andamios, en el extremo sur.
- **Spawn B (Cuervos)**: la boca de metro y el mercado cubierto, en el extremo norte.
- **Carril central**: la **Plaza Mayor**, con fuente, naranjos, quiosco y terraza de bar. Es una zona abierta y peligrosa, con coberturas (bancos, coches, macetones).
- **Carril oeste**: calle estrecha comercial (tiendas con persianas, toldos) y un callejón con contenedores. Combate cercano.
- **Carril este**: avenida algo más ancha con coches aparcados y un coche quemado. Una casa atravesable con escalera lleva a una azotea, posición de francotirador con contrajuego.
- **Conectores**: un patio interior que cruza de oeste a centro y un pasaje con arco que cruza de centro a este.
- **Verticalidad**: dos azoteas accesibles, balcones que no son accesibles y una planta baja de bar accesible.
- **Tiempo hasta el primer contacto**: unos 8–12 s corriendo desde cada spawn hasta la plaza.

## Modos
1. **Duelo por equipos** (TDM): 6v6, el jugador más 5 bots aliados contra 6 bots enemigos. Límite de 75 bajas o 10 minutos.
2. **Todos contra todos** (FFA): 8 jugadores, límite de 30 bajas.
3. **Galería de tiro** (práctica): dianas y bots estáticos para probar armas.

## Jugador
- Salud de 100. Se regenera a 25 por segundo tras 4 s sin recibir daño. El borde de pantalla se tiñe de rojo con el daño y aparece un indicador de dirección del impacto.
- Movimiento: andar a 4,6 m/s, esprintar a 6,8 m/s, agachado a 2,4 m/s, apuntando a 2,8 m/s. Salto de unos 1,1 m. Deslizamiento al agacharse durante el sprint (unos 9 m/s, decae en 0,8 s).
- Controles: WASD, ratón, Shift (esprint), C/Ctrl (agacharse/deslizar), Espacio (saltar; ante un obstáculo de 0,45–1,65 m, encaramarse), 4 o N (usar racha), clic izquierdo (disparar), clic derecho (apuntar), R (recargar), 1/2 o rueda (cambiar arma), G (granada), V (cuchillo), Tab (marcador), Esc (pausa).

## Armas (estadísticas iniciales)
| id | nombre | tipo | cargador | cadencia | daño | caída por distancia | ADS | recarga |
|---|---|---|---|---|---|---|---|---|
| toro_ar | TORO-7 | fusil de asalto | 30 | 650 rpm auto | 28 | 30→60 m hasta 20 | 0,22 s | 2,1 s / 2,6 s vacío |
| chispa_smg | CHISPA-9 | subfusil | 32 | 900 rpm auto | 21 | 12→30 m hasta 14 | 0,16 s | 1,9 s |
| bravo_pistol | BRAVO-45 | pistola | 12 | semi (máx. 400 rpm) | 34 | 15→35 m hasta 22 | 0,12 s | 1,4 s |
| trueno_sg | TRUENO-12 | escopeta de corredera | 6 | 70 rpm | 9 × 14 perdigones | 5→15 m hasta 5 | 0,25 s | 0,45 s/cartucho |
| halcon_sr | HALCÓN-338 | francotirador de cerrojo | 5 | 45 rpm | 110 | sin caída | 0,35 s | 3,0 s |

Multiplicadores por zona: cabeza ×1,6 (francotirador ×2), torso ×1, extremidades ×0,8.
Equipamiento: un arma principal, la pistola como secundaria, 2 granadas de fragmentación y cuchillo (V).

## Sensación ("game feel")
La referencia es la respuesta inmediata de los AAA del género:
- Retroceso con patrón aprendible y recuperación.
- Balanceo del arma y respiración.
- Inercia del arma al girar.
- Animaciones procedurales de recarga, esprint, inspección y salto.
- Hitmarkers con sonido y marcador de baja.
- Feed de bajas, puntos flotantes (+100), killcam simple y temblor de cámara con las explosiones.

## UI
- Estética militar limpia, con tipografía condensada.
- Menú principal con la escena del barrio de fondo.
- Selección de clase y armamento.
- Ajustes: sensibilidad, FOV (70–100), calidad gráfica (Baja/Media/Alta/Ultra), backend (Auto/WebGPU/WebGL2) y volumen.
- HUD: munición, salud, minimapa, puntuación, temporizador, feed de bajas e indicadores de granada.
