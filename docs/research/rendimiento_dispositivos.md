# Calidad gráfica y fluidez en muchos equipos: qué hacen otros y qué usamos

Fecha: 26 de diciembre de 2026. Buscado entre el 25 y el 26 de diciembre de 2026 en documentación oficial, charlas, estudios, foros, repositorios abiertos y publicaciones de X que se
dejan leer sin cuenta. Solo se citan páginas abiertas y leídas.

Cómo leer cada dato:

- **Medido por otros**: la fuente da cifras y condiciones. No son nuestro juego ni nuestros equipos.
- **Afirmado**: lo cuenta quien lo hizo, sin cifras o sin método.
- **Medido por nosotros**: versiones 0.41 a 0.43 en un i7-10700 con RTX 3060 Ti, Linux, 1920×1080, calidad Alta, 11 soldados, WebGPU. Es **un solo equipo**.
- **Cuenta**: operación nuestra con datos de otros. No es una medida.

## Conclusiones

1. **Lo que nos frena es el procesador, no la gráfica.** Medido por nosotros: el hilo del juego va al 100 % y la gráfica al 37 %. Casi todo ese tiempo (cerca del 80 %) es la librería
   preparando dibujos. La salida es dibujar menos cosas y preparar cada una más barato, no bajar la resolución.
2. **Las calidades de hoy no ayudan a un equipo con el procesador flojo.** Baja recorta sobre todo trabajo de gráfica. Hacen falta dos mandos: uno para la gráfica y otro para el procesador.
   Es lo que hacen HITMAN 2 y Unity.
3. **El juego tiene que elegir la calidad solo la primera vez**, medir un momento antes de dar el mando, recordarlo y no pisar nunca lo que elija el jugador. Es lo que recomiendan Intel y
   Unreal y lo que hace World of Tanks.
4. **La corrección automática en marcha tiene que saber quién frena y no insistir.** Un regulador que sube y baja la resolución crea los tirones que quería quitar. A nosotros nos pasa.
5. **Los tirones pesan más que la calidad de imagen.** Los estudios con jugadores lo repiten: un pico justo al apuntar baja la puntería; subir los gráficos no cambia el resultado. Regla:
   nada nuevo se compila, se sube a la gráfica ni se monta en plena partida.
6. **Hay cosas que no se recortan en ninguna calidad**: la luz, los materiales, la sombra cercana, la figura del rival a distancia de tiro y el humo que tapa.
7. **Antes de ampliar nada, hay que medir Baja y Media.** Nunca las hemos medido, y tampoco hemos probado en Windows, donde está el 93,6 % de los jugadores de Steam.

## Qué usamos

| Decisión | En qué se apoya | Estado |
|---|---|---|
| Preparar cada dibujo una sola vez mientras no cambie | Medido por nosotros: −6,2 ms de 18,2 en Albanchez, en los dos sentidos de la prueba | hecho (0.45) |
| Fundir las siluetas que solo dan sombra y no dibujar lo que tapan las casas | Medido por nosotros: de 694 a 234 dibujos en la Calle del Sol | hecho (0.45) |
| Mandos separados: «Calidad» (gráfica) y «Carga del procesador» | HITMAN 2, Unity | hecho (0.45): `Carga.js` |
| Elegir sola, con una prueba de un segundo y medio | Intel, Unreal, World of Tanks | hecho (0.45): `Equipo.js` |
| Corregir solo lo que frena y cerrar lo que no sirvió | caso medido de otro juego web y el nuestro | hecho (0.45): `Gobernador.js` |
| Tope de píxeles en Alta (el de 1440p) | un monitor 4K multiplica por cuatro el trabajo de 1080p | hecho (0.45) |
| Texturas de 2048 como máximo en Media | Cuenta: de 854 a 637 MB en Albanchez | hecho (0.45) |
| El mismo humo en todas las calidades | VALORANT: nada que cambie lo que se ve del rival | por hacer |
| Mejor estirado de imagen en Baja (FSR 1) | AMD: 0,3 ms o menos a 1440p en una 3060 Ti | por probar |
| Reintentar una vez si se pierde la gráfica al cargar | guía de WebGPU de Toji | hecho (0.44); en la 0.45 pregunta además cada 10 s durante 2 minutos si la gráfica ha vuelto |
| Límite de imágenes elegible y pausa a 30 | Google, Digital Foundry | hecho (0.45): elegible y automático, `Cadencia.js` |

## 1. Qué equipos tiene la gente

**Medido por otros.**

- [Encuesta de Steam](https://store.steampowered.com/hwsurvey/), noviembre de 2026. El reparto por clases es nuestro, hecho a mano sobre su lista: RTX 3060 o mejor, 55 %; gama media, 20 %;
  dedicada floja (GTX 1650, 1050 Ti), 7 %; integrada, 10 %; el resto, sin clasificar. Pantalla: 1080p, 50 %; 1440p, 22 %; 4K, 5 %. Con 8 GB de memoria o menos, cerca del 9 %.
- [Informe diario de Poki](https://a.poki-cdn.com/hardware-report/latest.json), 25 de diciembre de 2026, juegos de navegador: el 41 % juega en móvil o tableta, el 42 % tiene cuatro núcleos
  lógicos o menos y casi el 4 % no tiene aceleración gráfica.
- Contradicción: el público de Steam y el de los portales web no se parecen. Un juego de disparos con teclado y ratón está más cerca del primero, pero no tenemos datos propios.

**Cuenta.** Con las notas de [PassMark para gráficas](https://www.videocardbenchmark.net/gpu_list.php) y para [procesadores](https://www.cpubenchmark.net/compare/3747vs3830vs5157vs4104vs3042/Intel-i7-10700-vs-Intel-i5-1135G7-vs-Intel-N100-vs-Apple-M1-vs-Intel-i5-8250U) (25-12-2026), frente a
nuestro equipo de pruebas:

| Equipo | Veces más lento |
|---|---|
| GTX 1650 | 2,6 |
| Radeon 680M | 5,2 |
| Intel Iris Xe | 7,8 |
| Intel UHD 630 | 16 |
| Procesador i5-8250U o Intel N100, un solo hilo | 1,5 |
| Procesador i5-1135G7, un solo hilo | 1,1 |

Dos consecuencias. En gráficas la distancia entre equipos es enorme y en procesadores es pequeña: **quitar trabajo de procesador beneficia a todos casi por igual**, y las calidades tienen que
separar sobre todo la gráfica. Es una regla de tres con una prueba genérica, no una promesa.

## 2. Dos frenos, dos mandos

- **HITMAN 2** (afirmado, con cifras): un ajuste solo para el procesador decide cuántos personajes se calculan enteros en cada fotograma, 40, 80 o 120; la partida es la misma.
  [Intel](https://www.intel.com/content/www/us/en/gaming/resources/how-cpus-affect-your-gaming-experience.html).
- **Unity** etiqueta cada ajuste con el freno que ataca y lo que se nota: la resolución solo alivia a la gráfica; las cascadas de sombra, a los dos.
  [Lista de reguladores](https://docs.unity.com/en-us/engine/current/manual/analysis/runtime-performance-scaling/adaptive-performance/performance-metrics/scalers/reference).
- **three.js**: preparar cada dibujo es lo caro. [Propuesta abierta 35763](https://github.com/mrdoob/three.js/pull/35763) (30-11-2026): del 85 al 90 % de los dibujos se rehacen enteros aunque
  no cambie nada. No esperamos a que entre: lo hemos resuelto por nuestra cuenta.
- **FPS abierto hecho con three.js** (medido por otros, equipo puntero): pasar de 4 a 3 cascadas, de 1.178 a 988 dibujos.
  [Cambio 246](https://github.com/EdoardoLuciani/Claude-of-Duty/pull/246) (13-9-2026, MIT).

**Medido por nosotros.**

| Cambio | Antes | Después |
|---|---|---|
| Preparar cada dibujo una vez, Albanchez, en los dos sentidos | 18,2 ms de media; p99 de 24,6 a 26,3 | 12,0 ms; p99 de 18,7 a 22,4 |
| Siluetas, descarte y soldados fuera de la vista, Calle del Sol | 15,3 ms, 694 dibujos | 10,3 ms, 234 dibujos |
| Lo mismo, Albanchez (equipo cargado) | 28,0 ms, 813 dibujos | 18,9 ms, 290 dibujos |
| Los dos anteriores juntos, Calle del Sol: poner el primero con el segundo ya puesto | 10,3 ms | 8,1 ms |
| Colisiones, animación, marcador y muñecos, Albanchez | 19,6 ms | 17,0 ms |

La última fila va en el mismo sentido en las 13 comparaciones hechas, aunque cada una queda cerca del ruido. Cada fila es una comparación aparte y **no se pueden sumar**: la de los dos juntos muestra que, con menos dibujos, preparar cada uno más barato ahorra 2,1 ms y no 6,2. El conjunto completo de cambios está sin medir.

En una pantalla de 144 Hz imitada, solo con la primera fila, Albanchez pasa de casi siempre 20,8 ms (48 imágenes por segundo) a 13,9 ms en el 92 % de los fotogramas (72 imágenes).

**Aviso.** Al aliviar el hilo del juego sube el del proceso gráfico del navegador, de un 55 a un 80 % de un núcleo. En un equipo lento, ese será el siguiente tope.

## 3. Elegir la calidad la primera vez

- **Unreal**: prueba corta de procesador y de gráfica. **Intel** (9-3-2026) recomienda no medir mientras se compilan sombreadores, no repetir en cada arranque, no pisar lo elegido y poner un botón
  para volver a medir; avisa de que la primera pasada sale baja.
  [Guía de Intel](https://www.intel.com/content/www/us/en/developer/articles/technical/unreal-engine-optimization-chapter-2.html).
- **World of Tanks**: detección en el primer arranque y botón «Recomendado». [Ayuda](https://wargaming.net/support/en/products/wot/article/16379/).
- **Lo que deja saber el navegador**: Chrome y Edge dan el nombre de la gráfica; Firefox y Safari lo disfrazan. Desde
  [Chrome 152](https://developer.chrome.com/blog/new-in-chrome-152) (25-8-2026) hay además un nivel de procesador de 1 a 4, que
  [se asigna sobre todo por número de núcleos](https://wicg.github.io/cpu-performance): sirve de pista, no de medida. Por eso el nombre solo aparta lo claramente flojo y decide la prueba corta.
- **Portátiles con dos gráficas**: en Windows, Chrome usa casi siempre la integrada y no atiende a la preferencia de la página. Lo dice la
  [ayuda de Chrome](https://developer.chrome.com/docs/web-platform/webgpu/troubleshooting-tips) (17-10-2025). Toca avisar al jugador de que puede asignar la otra.
- **Pedir a la gente que toque ajustes sienta mal**: el jefe de Gearbox lo reconoció y pidió automatizarlo (afirmado, [13-9-2025](https://x.com/DuvalMagic/status/1966949950857900089)).

## 4. Corregir en marcha sin tirones

- **Umbrales** (medido por otros): Google considera lento un juego a 60 si el 10 % peor de los fotogramas pasa de 18,54 ms, y con holgura si no llega a 12,5.
  [Android vitals](https://support.google.com/googleplay/android-developer/answer/9886355?hl=en). Son para informes de miles de móviles; los usamos como punto de partida.
- **No insistir**: en un juego web de carreras, el propio regulador causaba un tirón cada pocos segundos; recordar la escala que falló dejó 30 cambios en 2 (una simulación de 300 s).
  [Cambio 196](https://github.com/brycejmurrin/f1-game/pull/196) (22-9-2026; todos los derechos reservados: se cita la idea, no el código).
- **Medido por nosotros**: con una pantalla de 144 Hz imitada, la resolución bajaba a 0,85 y volvía a 1 cada 28 segundos sin ganar nada, con un fotograma de 28 a 35 ms en cada cambio. La versión nueva
  no cambia nada si frena el procesador; si frena la gráfica, baja y se queda. Cuánto gana en ese caso está sin medir en pareja.
- **Ritmo**: 30 imágenes mal repartidas se ven peor que 30 parejas ([Google Swappy](https://developer.android.com/games/sdk/frame-pacing)). Con 144 Hz solo salen parejas 144, 72, 48 y 36. El límite viene en «Automático» y se puede quitar o fijar en Ajustes › Gráficos.

## 5. Los tirones

- **Medido por otros**: 38 personas en un juego de disparos propio; un pico al apuntar baja puntería y puntos, y al recargar o girar solo se nota
  ([NVIDIA y WPI, septiembre de 2025](https://research.nvidia.com/publication/2025-09_timing-matters-impact-event-specific-frametime-spikes-first-person-shooter)).
- **Medido por otros**: 21 personas; mandan los tirones y la calidad gráfica casi no cambia el resultado, aunque se aprecia
  ([I3D, mayo de 2026](https://research.nvidia.com/publication/2026-05_impact-graphical-fidelity-and-frame-time-stutter-first-person-shooter-game)). Son picos mucho mayores que los nuestros.
- **Medido por otros**: un juego web de disparos pasó de 21 a 31 fotogramas de más de 50 ms a ninguno al dejar de montar los personajes en cada reaparición
  ([17-12-2026](https://discourse.threejs.org/t/99320)).
- **Medido por nosotros**: en partida no se compila ningún sombreador. Los tirones venían de la sombra de cada soldado montada al vuelo y del cambio de reflejo al andar. Con los cambios ya escritos, aún sin integrar, en Albanchez los
  fotogramas de más de 25 ms de esos dos tipos pasan de 14 a 1; en la Calle del Sol, los de más de 33 ms, de 5 a 1.
- **Queda sin remedio** una pausa de 8 a 18 ms cada 40 a 60 segundos, cuando el navegador recoge memoria a fondo, y algún pico suelto de 10 a 12 ms sin causa conocida. Lo que ayuda en general es
  [tener menos memoria viva y crear menos basura](https://v8.dev/blog/trash-talk) (2019).

## 6. Bonito y barato

- **ARC Raiders** (afirmado, vía [Digital Foundry](https://multiplayer.it/notizie/come-gira-arc-raiders-su-pc-lo-rivela-analisi-di-digital-foundry.html)): sin las técnicas más caras de Unreal; el aspecto sale de materiales y luz.
- **Lo más caro para lo poco que se ve** en Battlefield 6: sombra del sol y oclusión al máximo ([resumen](https://opencritic.com/news/22194/these-two-battlefield-6-settings-are-killing-your-performance), de segunda mano).
- **Lo que sí se nota** en Kingdom Come 2: perder la sombra de los objetos pequeños ([comparativa](https://en.gamegpu.com/test-gpu/rpgrolevye/kingdom-come-deliverance-2-obzor-i-sravnenie-graficheskikh-nastroek)).
- **VALORANT** (30-6-2020): nada que cambie lo que se ve del rival; ni sombras móviles en la zona de juego ni humo distinto por calidad ([Riot](https://www.riotgames.com/en/news/valorant-shaders-and-gameplay-clarity)).
- **En una gráfica floja mandan los efectos de pantalla** (medido por otros, GTX 1050, 1080p, fotograma entero de ejemplos sueltos): oclusión 11,5 ms, reflejos 18,6
  ([propuesta 35641](https://github.com/mrdoob/three.js/pull/35641), abierta).
- **Reescalado**: [FSR 1](https://gpuopen.com/fidelityfx-superresolution/) (MIT) cuesta 0,3 ms o menos a 1440p en una 3060 Ti y viene ya con three.js. El temporal de three.js, al 75 % de resolución, pierde
  nitidez en movimiento: 0,901 de parecido contra 0,972 del suavizado normal. El que ese mismo proyecto hizo por su cuenta empata, 0,972, y ahorra 1,6 de 6,3 ms a 4K
  ([cambio 1079](https://github.com/EdoardoLuciani/Claude-of-Duty/pull/1079), 13-12-2026, MIT, una gráfica puntera de AMD). Solo a prueba, y solo en Media.
- **Medido por nosotros**, gráfica en Alta: 6,4 ms de media en Albanchez y 7,9 en la Calle del Sol. El mundo se lleva entre un tercio y la mitad; la oclusión, 1,3; los reflejos, de 0,8 a 1,1.

**Contradicción.** Quien juega a competir baja antes las sombras (62,7 % de 42 configuraciones de [Dota 2](https://arxiv.org/html/2507.06790v1)); quien mira la imagen echa de menos las sombras cercanas. Las
nuestras no se quitan nunca: se acortan.

## 7. Carga, descarga y memoria

- **Medido por nosotros**: cada mapa son unos 200 MB de descarga y hoy es la misma en todas las calidades. Texturas en la gráfica en Albanchez: 854 MB sin tope, 637 con 2048 y 342 con 1024. Desde la 0.45, Media usa el tope de 2048 y Baja el de 1024.
- **Segunda visita (0.45), medido por nosotros** en un banco que imita el servidor de la web: 0 MB; con dos archivos cambiados entre versiones, 4,2 MB. Antes, 152,6 MB cada vez que se publicaba.
- Los archivos nuevos de mallas bajan de 52,6 a 16,1 MB (Albanchez) y de 26,3 a 9,6 (Calle del Sol). La carga pasa de 24,6 a 20 segundos con los cambios de memoria (una sola pareja, con el equipo ocupado).
- Valve exige que la configuración **de serie** dé 30 imágenes a 800p en Steam Deck ([requisitos](https://partner.steamgames.com/doc/steamhardware/compat)). Allí iremos por WebGL2: en Linux solo tiene WebGPU cerca del
  20 % de los navegadores ([web3dsurvey](https://web3dsurvey.com/webgpu), consultado el 26-12-2026).
- No pasamos a KTX2: nuestro formato ya se comprime en la gráfica al cargar y pesa menos por la red.

## 8. La gráfica que se cae al cargar

**Medido por nosotros.** A veces, al cargar con WebGPU, nuestro equipo pierde la gráfica. Compilando los sombreadores a la vez, 2 de 8 cargas; de uno en uno, 0 de 8 en una tanda y 2 de 8 en otra. Con tan pocas cargas no se
puede decir que ir de uno en uno lo mejore. **No conocemos la causa.**

Contado después con más cargas: la 0.44 cayó en 2 de 37; la primera 0.45, en 4 de 38; creando los sombreadores de verdad de uno en uno y soltando la memoria que se escapaba,
en 0 de 61. La diferencia es clara pero no es una prueba de la causa.

Dos hipótesis, ninguna demostrada en nuestro caso:

- Un fallo entre el núcleo de Linux, el aislamiento de seguridad de Chrome y el controlador de NVIDIA, contado y medido por un usuario
  ([foro de NVIDIA, octubre de 2026](https://forums.developer.nvidia.com/t/385466)). A favor: mismo sistema y misma marca. En contra: otros controladores, otro núcleo, y a él le falla presentando imágenes, no cargando.
- Un controlador de NVIDIA que no aguanta compilar en varios hilos ([caso con nuestra misma versión](https://github.com/KytyPS5/KytyPS5/issues/2069), 2-11-2026). El remedio que proponen está sin confirmar.

Qué hacemos: contar al menos 20 cargas por variante y, mientras, reintentar **una** vez con la misma calidad. Si se pierde otra vez, WebGL2. La
[guía de Toji](https://toji.dev/webgpu-best-practices/device-loss.html) explica que Chrome deja sin gráfica a una página que cae dos veces en dos minutos, y a
todas las páginas a la tercera.

**Desactivar el aislamiento de Chrome quita una protección. No se recomienda a ningún jugador.**

## 9. Cómo se prueba con un solo equipo, y qué no se puede decir

- El freno de procesador del navegador para el hilo principal de la página y [no toca el proceso de la gráfica](https://developer.chrome.com/blog/devtools-grounded-real-world) (4-4-2025), ni imita el calor. Usamos ×1,6 y ×2, que son
  portátiles viejos. ×4 se parece a un móvil.
- Se añade limitar los núcleos del navegador entero y pintar a 4K para que mande la gráfica.
- **No podemos afirmar nada, hasta probarlo en un equipo de verdad**, sobre Windows, gráficas AMD, Intel o Apple, Safari, Firefox, Steam Deck, memoria compartida, batería o calor.

## 10. Descartado

| Idea | Por qué no |
|---|---|
| Bajar la resolución cuando frena el procesador | No gana nada y cada cambio es un tirón. Medido por nosotros |
| WebGL2 como vía rápida | El modo de respaldo de three.js no es más rápido: 10,3 ms contra 9,7 ([foro, 29-5-2026](https://discourse.threejs.org/t/91904)) |
| Paquetes de dibujo grabados | 1,62 contra 1,59 ms en [un caso parecido](https://github.com/EdoardoLuciani/Claude-of-Duty/pull/1007); y con nuestros materiales no se activan |
| Meshlets | Nuestro freno no son los triángulos, y dejan fuera soldados, hojas y colores por vértice |
| Dibujar en otro hilo | [+54 ms de retraso](https://github.com/bldrs-ai/Share/issues/2055) de ratón y teclado: inaceptable en un juego de disparos |
| Hornear la sombra del sol | Las siluetas fundidas quitan el mismo trabajo sin cambiar la imagen |
| Menos soldados en equipos flojos | Cambia la partida y ya cuestan solo 1,2 ms |
| Imponer 30 imágenes | Se ofrece; no se impone |
| Cambiar de motor | Se perdería lo hecho; el freno está localizado |

## 11. Lo que no se pudo leer

Reddit, varias incidencias de Chromium que piden cuenta, algunos blogs (Medium, Eurogamer, TechSpot, Epic) y dos documentos demasiado grandes. No se crearon cuentas ni se pasaron controles antirrobots. No
encontramos ningún caso público igual a nuestra caída al cargar, ni a nadie que publique cuánto acierta su elección automática de calidad.
