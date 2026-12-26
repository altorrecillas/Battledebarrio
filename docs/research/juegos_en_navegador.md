# Juegos grandes en el navegador: qué hacen y qué nos vale

Fecha: 26 de diciembre de 2026. Mirado en artículos que desmontan juegos grandes en el navegador, en la documentación que publica el autor de uno de ellos y en las notas de Chrome y de
la norma de WebGPU. De esos juegos solo se toman ideas: no se ha copiado código, ni archivos, ni diseños, y no se ha arrancado ninguno.

Cómo leer cada dato:

- **Medido por nosotros**: versión 0.45, i7-10700 con RTX 3060 Ti, Linux, Chromium 156. Es **un solo equipo**.
- **Calculado**: operación nuestra con los archivos reales de los mapas. No es una medida.
- **Medido por otros**: la fuente da cifra y manera de obtenerla.
- **Contado**: lo dice quien lo hizo, sin cifras comprobables.

## Conclusiones

1. **Se puede hacer un juego grande sin las cabeceras de aislamiento.** GitHub Pages no deja ponerlas, y uno de los casos más grandes (2,9 GB publicados) tampoco las usa ni tiene
   hilos. Las necesitan quienes traen un motor ajeno compilado, no un juego propio en three.js. No perseguimos hilos.
2. **Nuestro reparto de texturas ya es el adecuado. Traer y quitar tamaños en marcha no compensa.** Ahorraría de 200 a 310 MB en Media y Alta (calculado), pero no cambia qué tarjeta puede
   con qué calidad: con 4 GB cabe Alta y con 2 GB cabe Baja, igual que hoy.
3. **Guardar más pequeñas para siempre las que nunca se ven de cerca no sirve**: ahorra de 9 a 12 MB de unos 680. En nuestros mapas se llega a tocar casi todo.
4. **Hemos encontrado una pantalla en negro que nadie avisa.** En una gráfica que solo dé el «modo de compatibilidad» de WebGPU, el juego carga, enseña el marcador y no dibuja nada.
   Hay dos causas localizadas: el fondo de 8192 puntos y el suavizado del arma. Hoy debería afectar solo a móviles Android antiguos; el vigilante que falta vale para cualquier equipo.
5. **Una descarga que se queda callada nos deja la barra parada para siempre, y un sonido que falla una vez se pierde toda la visita.** Las dos cosas, comprobadas.
   GTA V, Cyberpunk y Road Rash llevan un vigilante para eso.
6. **Los sombreadores ya salen idénticos en cada carga**, así que la memoria de sombreadores del navegador funciona con nosotros. No hace falta grabar recetas como hacen los motores traídos
   de consola.
7. **Lo que más se repite en todos es corregir averías de equipos ajenos, no ir más rápido**: archivo cortado, copia estropeada, gráfica perdida, segunda pestaña, memoria justa.

## Qué hacer, por ganancia para el jugador entre esfuerzo

| # | Idea | Qué gana el jugador | Esfuerzo | De dónde sale |
|---|---|---|---|---|
| 1 | **Vigilante de descarga atascada** en `core/descarga.js`: si no llegan datos en unos 20 s, se corta y se reintenta; espera entre intentos con algo de azar | No quedarse en la pantalla de carga | Pequeño: un archivo | GTA V, Cyberpunk, Road Rash. Fallo comprobado: a los 40 s seguía esperando, con una sola petición |
| 2 | **Que todo pase por `descarga()`**: sonidos, cielos, celdas de visibilidad | Un corte de un segundo no deja el arma muda ni quita la criba de lo que tapan las casas | Pequeño: tres sitios | Fallo comprobado en los sonidos; en lo demás, leído en el código |
| 3 | **Red de seguridad contra el negro**: si la gráfica solo da el modo recortado, o si llegan muchos errores de validación seguidos, volver a arrancar en WebGL2 | Se ve el juego en vez de una pantalla negra con marcador | Pequeño: `Engine` y `GpuGuard` | Fallo comprobado; la idea del segundo arranque, de Bike Around NYC |
| 4 | **Archivos con huella y guardados en el equipo**, comprobando tamaño o huella antes de reutilizarlos | La segunda visita y cada versión nueva no vuelven a bajar unos 200 MB | Medio. Encargo aparte (descargas) | Casi todos |
| 5 | **Paquete ligero de texturas** para Baja y para el arranque de emergencia | De 80 a 90 MB menos de descarga por mapa justo en los equipos y conexiones peores | Medio: herramientas y cargador | NFSMW Online, Bike Around NYC. Ya estaba en el plan |
| 6 | **Esperar a que el navegador devuelva la gráfica** tras perderla: preguntar cada 10 s durante 2 minutos antes de decir que no hay aceleración | No leer un consejo equivocado después de un fallo del controlador | Pequeño: `Equipo` y `GpuGuard` | Underground 2 |
| 7 | **Aviso de segunda pestaña** (`navigator.locks`) | Dos pestañas en Alta son unos 4 GB de gráfica; evita quedarse sin memoria sin saber por qué | Pequeño, unas 20 líneas | NFSMW, Underground 2 |
| 8 | **Recordar entre visitas** que WebGPU falla en ese equipo, por versión del juego | No repetir el fallo cada día: hoy se olvida al cerrar la pestaña | Muy pequeño | Bike Around NYC, NFSMW Online |
| 9 | **Orden de descarga**: el mapa con prioridad alta y los sonidos con baja | Poco: son 514 peticiones, pero solo 6,7 MB de unos 200 | Muy pequeño | GTA V, Bike Around NYC |

Los puntos 1, 2 y 3 tocan averías que hoy existen. Si solo se hace una tanda, que sean esos.

## Memoria de la gráfica y texturas, con nuestros mapas

### Cuánto ocupa hoy

Proceso de la gráfica entero, en partida, a 1920×1080. **Medido por nosotros**, 0.45:

| | Baja (dibuja a 1440×810) | Media | Alta |
|---|---|---|---|
| Albanchez | 1261 MB | 1824 MB | 2200 MB |
| Calle del Sol | 1100 MB | 1688 MB | 1980 MB (1958 en otra toma) |

De eso, las texturas comprimidas son 821 MB en la Calle del Sol en Alta. En la 0.43, con el mismo reparto: 854 y 781 MB sin tope, 637 y 590 con tope de 2048 (el de Media), 342 y 294
con tope de 1024 (el de Baja). El resto, más de la mitad, son imágenes intermedias, mapas de sombra, geometría y el propio navegador.

### Cuánto haría falta de verdad

**Calculado**, sin gráfica: se monta el mapa como lo hace el juego, se recorren las celdas por las que se puede andar (1987 en la Calle del Sol; una de cada cuatro de las 10.178 de Albanchez) y, para cada
textura del mapa y de sus piezas, se mira a qué distancia queda lo más cercano que la lleva y qué tamaño hace falta para que un punto de textura sea un punto de pantalla (1080 líneas, campo
de visión de 80 grados). No entran soldados, armas, luz horneada ni fondo. Se cuenta la textura entera antes de quitar los tamaños sin detalle, cosa que el juego ya hace: las cifras reales son
algo menores en todas las filas.

| MB de texturas del mapa | Calle del Sol, Alta | Media | Baja | Albanchez, Alta | Media | Baja |
|---|---|---|---|---|---|---|
| Todo cargado, como hoy | 662 | 566 | 310 | 701 | 605 | 380 |
| Tope fijo: lo máximo que hace falta desde cualquier celda | 653 | 557 | 301 | 689 | 593 | 369 |
| En marcha, según lo que se ve: sitio normal (mediana) | 97 | 90 | 59 | 103 | 71 | 42 |
| En marcha, el peor sitio | 251 | 229 | 119 | 285 | 195 | 100 |
| En marcha, con la mira de 4×: el peor sitio | 433 | 369 | 193 | 388 | 313 | 179 |

Qué dice la tabla:

- **El tope fijo no sirve** (−1 a −3 %). Solo sobran las macetas altas, los calentadores de tejado y las matas. El motivo es que se anda pegado a casi todo.
- **En marcha sí sobraría memoria**: hay que reservar para el peor sitio con mira, así que quedan de 200 a 310 MB en Media y Alta y de 120 a 200 MB en Baja.
- **Saber qué tapan las casas casi no añade nada** a saber la distancia: 97 en vez de 100 MB en la Calle del Sol. Con la distancia bastaría.
- **Las texturas de 4096 de los vehículos** (de 64 a 96 MB, solo en Alta) dejan de notarse a partir de 2,2 o 2,5 m. Es el primer recorte si algún día hace falta.

### ¿Merece la pena en tarjetas de 2 y 4 GB?

**No.** Con 4 GB, Alta (2,0 a 2,2 GB) ya cabe con holgura. Con 2 GB, Media (1,7 a 1,8 GB) no cabe cómoda y seguiría justa después del recorte (1,5 GB, más lo que
gaste el sistema); Baja sí cabe, y es la calidad que esas tarjetas pueden mover por velocidad. A cambio habría que subir texturas en plena partida, que es una de las causas de tirones que ya
quitamos.

Si hiciera falta bajar memoria, hay sitios mejores. Medido por nosotros en la 0.43, en Albanchez: 370 MB de imágenes intermedias, 235 MB de mapas de sombra y 95 MB del suavizado del arma.

## Modo de compatibilidad de WebGPU

**Qué es.** Una versión recortada de WebGPU para gráficas viejas, sin controlador de Vulkan 1.1 o DirectX 12. Se pide de forma expresa y el equipo contesta con menos funciones.

**¿Lo admite three r188? Sí.** Leído en su código: siempre pide la gráfica en ese modo, activa todo lo que el equipo tenga y, si es de las recortadas, quita el suavizado por muestras y
cambia la lectura de profundidad. No hay que activar nada, y por eso mismo **nuestro juego ya entra ahí sin haberlo decidido**.

**Qué pasa hoy.** Medido por nosotros, fingiendo una gráfica recortada sobre la de verdad, en los dos mapas y en Alta: el juego carga, compila sus sombreadores y empieza la partida **en negro**,
con marcador y minimapa. Llegan unos 2000 errores en los primeros segundos y el vigilante de la gráfica no reacciona, porque solo atiende a la falta de memoria y a la pérdida. Causas vistas:

1. Ese modo da 4096 puntos de lado si no se pide más, y el fondo de cada mapa mide 8192 de ancho. La textura se rechaza y anula el dibujo.
2. Resuelto eso, el arma se dibuja con cuatro muestras por punto sobre un formato que ese modo no deja suavizar. three quita el suavizado general, pero no el que pedimos a mano en
   `Pipeline.js`.

Con las dos cosas corregidas en una copia, la Calle del Sol en Baja carga y prepara sus sombreadores sin ningún error de validación. No hemos llegado a ver la imagen: la gráfica de pruebas estaba
ocupada y se quedó sin memoria antes de empezar la partida. Puede haber una tercera causa.

**Qué hacer.** Lo más barato y seguro: si la gráfica no trae `core-features-and-limits`, arrancar en WebGL2, que ya está probado. Lo otro (pedir el límite, quitar esas muestras y volver a mirar) solo tiene
sentido si un día Windows entra en ese modo.

**Otra consecuencia.** Dos sitios nuestros preguntan por la gráfica sin admitir el modo recortado. En esos equipos la detección cree que no hay WebGPU, y el juego se queda en 16 texturas por
sombreador y sin sondas de reflejos, aunque la gráfica dé más.

**¿A qué equipos abre la puerta?** Hoy, a casi ninguno de los nuestros:

- Chrome lo tiene desde la 146 **solo en Android**, sobre OpenGL ES 3.1. En ChromeOS y en Windows con DirectX 11 decía estar explorándolo ([Chrome 146](https://developer.chrome.com/blog/new-in-webgpu-146)).
- En noviembre de 2026, el autor de Underground 2 sigue viendo bloqueado DirectX 11 en Chrome para Windows, y deja fuera las Intel HD 4000 a 4600 ([guía](https://github.com/th0mk/nfsu2-web/blob/HEAD/docs/web/PLAYING.md)).
  Una web de terceros afirma lo contrario; no lo hemos podido confirmar.
- Safari no lo tenía previsto y Mozilla no se había comprometido ([anuncio de Chrome](https://groups.google.com/a/chromium.org/g/blink-dev/c/N3RlLGCOTJ4/m/loneRTlPBwAJ)).

**Qué ganaríamos el día que llegue a Windows.** Medido por nosotros a igual calidad: WebGPU gasta alrededor de 1 ms menos de procesador por imagen que WebGL2 (Baja 4,9 contra 6,0 ms en Albanchez y
4,0 contra 5,0 en la Calle del Sol). Para un equipo flojo es buena noticia, pero las gráficas afectadas son tan lentas que irían en Baja igualmente.

**Decisión:** no perseguirlo, pero dejar de quedarnos en negro en él.

## Sin cabeceras de aislamiento

| Qué se pierde | ¿Nos importa? |
|---|---|
| Memoria compartida entre hilos (`SharedArrayBuffer`) y WebAssembly con hilos | No. Nuestro freno es la preparación de dibujos de three, que va en un hilo pase lo que pase |
| Reloj fino: de 5 a 100 microsegundos | No. Medimos imágenes de 7 a 16 ms |
| Medir la memoria exacta de la página | Poco. Solo en pruebas |

**Lo que sí funciona sin ellas**: trabajadores normales pasándoles la memoria, descodificar imágenes y sonido fuera del hilo del juego, guardar archivos, candados entre pestañas y WebGPU.

**El truco de poner las cabeceras con un trabajador de servicio** existe, pero obliga a recargar en la primera visita y no nos daría nada que usar. Descartado.

Una trampa para nuestras pruebas: los bancos sirven el juego con esas cabeceras y la web publicada no. Lo que dependa de ellas saldría bien en casa y mal en la calle.

## Lo que ya tenemos

| Lección de otros | Lo nuestro |
|---|---|
| Comprimir las texturas en la gráfica, en el formato que lee directamente | `TextureCompressor`, y además quita los tamaños que no aportan detalle |
| Topes de textura por equipo | Baja 1024, Media 2048, Alta sin tope |
| Comprobar si cabe antes de cargar | Reserva de prueba, con límite de 2 s por si la gráfica no contesta. Cyberpunk vio esperas de hasta 63 s en algún Android |
| Preparar los sombreadores antes de dar el mando | `Compilador`, tras la pantalla de carga. GTA V los prepara en marcha y se salta dibujos mientras: deja huecos blancos |
| Que el navegador reaproveche los sombreadores de la visita anterior | Medido por nosotros: 181 de 181 textos idénticos entre dos cargas (Calle del Sol, Baja, WebGPU por programa) |
| Empezar a bajar antes del primer clic | Desde que se abre la página |
| Repetir las descargas que fallan | `core/descarga.js`, cuatro intentos (le falta lo de la fila 1) |
| Recuperarse de perder la gráfica, por escalones | `GpuGuard`: igual, WebGL2 y, a la tercera, parar |
| Avisar de que se usa la gráfica integrada habiendo otra | `Equipo`, en Windows |
| Elegir calidad en la primera visita y poder volver a medir | `Equipo` |
| Resolución aparte del marcador; no insistir si frena el procesador | `Gobernador` |
| No dibujar lo que tapan las casas, decidido de antemano | Celdas de visibilidad horneadas |
| Soltar el mapa anterior al cambiar | `Assets.sueltaAnterior` (otra revisión está cerrando una fuga que queda) |
| Informe para copiar cuando algo va mal | Botón «Copiar informe» |

## Lo que no nos sirve

| Idea | Por qué no |
|---|---|
| Pedir trozos de 4 KB a 32 MB de un archivo enorme | Es para juegos con archivos de gigabytes. Los nuestros son pequeños y hacen falta todos |
| Almacén propio de bloques con diario | Lo mismo. Con guardar archivos enteros basta |
| Motor en un trabajador, o dibujar desde él | Retraso de ratón. Ya estaba descartado |
| Mezclador de sonido propio | Lo necesitan los motores traídos de fuera. Nosotros usamos el del navegador, que ya va aparte |
| Reloj de 1 ms para esquivar el de Windows | Afecta a esperas entre hilos. Nuestro límite va con el refresco de la pantalla |
| Agrupar los envíos a la gráfica de cada dibujo | Nos quedan 0,3 ms ahí desde la 0.45 |
| Saltarse dibujos mientras se prepara su sombreador | En un juego de disparos, un rival invisible es peor que esperar en la carga |
| Grabar una lista de sombreadores y prepararlos por adelantado | Ya se hace al cargar, y el navegador los reconoce |
| Traer el mundo por zonas | Mapas pequeños: en una misma partida hace falta todo |
| Pedir almacenamiento permanente al navegador | En Firefox saca una pregunta al jugador |
| Quitar sombras en equipos flojos | El plan de calidad lo prohíbe para la sombra cercana. En GTA V eran un tercio de los dibujos; aquí ya se funden en siluetas |

## Qué contó cada uno

**Bike Around NYC**, 22-12-2026. Es el más parecido a nosotros: three.js con WebGPU, WebGL2 de respaldo y alojamiento sin servidor propio. 802 archivos con la huella en el nombre, 80,7 MB en total
(medido por el articulista), que se comprueban antes de reutilizarlos. Primero lo cercano, con prioridad alta. Juego de archivos aparte para móvil. Si la gráfica rechaza un sombreador, lo apunta y vuelve
a arrancar sin WebGPU. La carga bajó de 48 a menos de 20 s (contado por su autor).

**NFSMW Online**, 23-10-2026. Motor nuevo sin hilos ni aislamiento. 2,93 GB publicados y una carpeta ligera de 434 MB (medido por el articulista). Baja 1,15 GB antes de la primera imagen. Si se queda sin memoria de
gráfica, la siguiente vez arranca en ligero. En Firefox entra siempre en ligero, por falta de memoria de gráfica (contado).

**NFSMW en itch.io**, 23-10-2026. Comprueba que el servidor devuelve el trozo pedido, junta las peticiones repetidas, impide la segunda pestaña y distingue si falla la conexión del jugador o el servidor. Solo
enseña el aviso de carga si la espera pasa de 300 ms.

**GTA V**, 6-10-2026. Lo escrito en el equipo no se da por bueno hasta que está cerrado, y todo se tira si cambia la versión. Distingue lo urgente de lo que se adelanta: antes, lo urgente esperaba hasta 6,6 s (contado
en su código). En equipos de 4 GB baja la memoria de gráfica de 1,16 a 0,5 GB y quita las sombras.

**Cyberpunk 2077**, 27-10-2026. Cifras de los comentarios de su autor: unas 70 visitas al día morían por la descarga cortada del programa. Si nada avanza en 75 s, recarga; a la segunda, borra lo guardado. Dejó de
esperar a que todos los sombreadores estuvieran listos y la carga pasó de 43 a 37 s.

**Need for Speed Underground 2**, octubre a diciembre de 2026. Es el único del que hay datos escritos por su autor. Quitar reflejos, desenfoques y brillos en móvil deja los dibujos de 1639 en 1118, los pases de 30 en 4 y la
gráfica en menos de la mitad (−54 %, medido por él en un ordenador). El suavizado cuesta de 1 a 1,5 ms a 2560×1440 en un M4 Pro. Cada coche de otro jugador, unos 0,28 ms de hilo en un Ryzen 5900X. Un iPhone se cerró por memoria al
cargar 22 coches a la vez. Tras un cuelgue, Chrome no devuelve la gráfica en unos dos minutos. La prensa añade solo descargas de 1,4 a 2 GB y «hasta 120 imágenes», sin método.

**Road Rash**, 27-10-2026. three.js. Todo cargado antes de la cuenta atrás, unos 10 MB por carrera.

## Qué no se ha podido comprobar

- El modo de compatibilidad en una gráfica que de verdad solo tenga eso. Lo nuestro es una imitación: mismo recorte de funciones, otro controlador. Tampoco la imagen con el arreglo completo.
- Qué enseña Chrome tras perder la gráfica con el juego puesto (fila 6): es lectura de código nuestro y experiencia ajena.
- Firefox, Safari, AMD, Intel y Windows. Nada de esto se ha probado ahí.
- Cuántos jugadores tienen el problema de la fila 3. No recogemos datos de nadie.
- La ficha de TechPowerUp sobre Underground 2 no se dejó leer (error 403). Los artículos no dan el código de los autores, y sus cifras de velocidad casi nunca dicen el equipo.

## Fuentes

- Satyajit Ghana: [NFSMW Online](https://ai.satyajit.si/articles/nfsmw-online) · [NFSMW en itch.io](https://ai.satyajit.si/articles/nfsmw-web-port) ·
  [GTA V](https://ai.satyajit.si/articles/gta5-in-the-browser) · [Cyberpunk 2077](https://ai.satyajit.si/articles/cyberpunk-2077-in-a-browser-tab) ·
  [Bike Around NYC](https://ai.satyajit.si/articles/bike-around-nyc) · [Road Rash](https://ai.satyajit.si/articles/road-rash-in-a-browser-tab)
- th0mk, Underground 2: [repositorio](https://github.com/th0mk/nfsu2-web), con su [guía de juego](https://github.com/th0mk/nfsu2-web/blob/HEAD/docs/web/PLAYING.md) y los comentarios de `device.ts` y `phonegraphics.ts`
- Prensa: [Notebookcheck, 4-11-2026](https://www.notebookcheck.net/Browser-based-Need-for-Speed-Underground-2-Revived-brings-arcade-style-street-racing-back-with-an-online-component-in-tow.1441609.0.html) ·
  [PC Games Hardware, 3-11-2026](https://www.pcgameshardware.de/Need-for-Speed-Underground-2-Spiel-24742/News/Browser-Port-Online-Free-Roam-Multiplayer-1558758/)
- WebGPU: [modo de compatibilidad, propuesta](https://github.com/gpuweb/gpuweb/blob/main/proposals/compatibility-mode.md) · [cómo probarlo](https://webgpufundamentals.org/webgpu/lessons/webgpu-compatibility-mode.html) ·
  [Chrome 146](https://developer.chrome.com/blog/new-in-webgpu-146) · [Chrome 157 a 160](https://developer.chrome.com/blog/new-in-webgpu-157-160) ·
  [anuncio de lanzamiento](https://groups.google.com/a/chromium.org/g/blink-dev/c/N3RlLGCOTJ4/m/loneRTlPBwAJ) · [estado por navegador](https://github.com/gpuweb/gpuweb/wiki/Implementation-Status)
