# Jugar con mando

Todo el juego se maneja con un mando: los menús, elegir mapa y arma, la partida, la pausa y los ajustes. Valen los de Xbox (One, Series, Elite y 360), los de PlayStation 4 y 5 y casi cualquier otro.

**Lo primero:** enciende el mando, abre el juego y **pulsa A con el juego delante**. El navegador no enseña el mando a la página hasta que se pulsa un botón. Al hacerlo sale «Mando conectado».

## Conectarlo

**Con cable USB** (lo más sencillo): enchúfalo y pulsa A. El cable tiene que ser de datos; los que solo cargan no sirven.

**Por Bluetooth:** enciende el mando y mantén pulsado el botón pequeño de emparejar (arriba, junto al conector) unos 3 segundos, hasta que la luz parpadee deprisa. En los de PlayStation, mantén a la vez el botón PS y el de compartir. Después:

- **Linux:** Ajustes → Bluetooth → elige «Xbox Wireless Controller». Cuando la luz se queda fija, ya está. Si te ofrece confiar en él o conectarlo solo, di que sí.
- **Windows:** Configuración → Bluetooth y dispositivos → Agregar dispositivo → Bluetooth.
- **Mac:** Ajustes del Sistema → Bluetooth → Conectar.

Los primeros mandos de Xbox One no tienen Bluetooth y solo van por cable. Se reconocen porque el botón de encendido está en una pieza negra brillante aparte, no en el mismo plástico del frontal.

Un mando emparejado con la consola o con otro ordenador se va con ese al encenderlo: hay que volver a emparejarlo.

## Controles

| Botón (Xbox) | PlayStation | Qué hace |
|---|---|---|
| Palanca izquierda | igual | Andar |
| Palanca derecha | igual | Mirar |
| RT | R2 | Disparar |
| LT | L2 | Apuntar |
| RB | R1 | Granada (mantener: aguantarla en la mano) |
| LB | L1 | Usar la racha de bajas |
| A | ✕ | Saltar, trepar |
| B | ○ | Agacharse; corriendo, deslizarse |
| X | □ | Recargar. Mantener, con un arma a los pies: cambiarla por la que llevas |
| Y | △ | Cambiar de arma |
| Pulsar palanca izquierda | L3 | Correr; con mira telescópica, aguantar la respiración |
| Pulsar palanca derecha | R3 | Cuchillo |
| Cruceta ↑ / ↓ | igual | Modo de fuego / mirar el arma |
| Cruceta ← / → | igual | Arma secundaria / racha |
| View (dos cuadros) | Compartir / Create | Puntuaciones (mantener) |
| Menu (tres rayas) | Options | Pausa |

**En los menús:** cruceta o palanca izquierda para moverse, A elige, B vuelve, LB y RB cambian de pestaña.

En **Ajustes → Mando** (con el mando, Ajustes se abre ahí) se cambian la sensibilidad, la ayuda de puntería, la respuesta de las palancas, sus zonas muertas y la vibración. También el reparto de los botones: «Normal» (el de la tabla), «Táctico» (agacharse y cuchillo cambiados) o «Arriba» (se dispara con RB y se apunta con LB), y las palancas para zurdos.

## Si no lo detecta

1. **Pulsa A** con el juego en primer plano. Si está en otra pestaña o minimizado, no llega nada. En **Ajustes → Mando** se ve si el navegador lo ha encontrado.
2. **Cierra el navegador del todo y vuelve a abrirlo** con el mando ya encendido. Luego entra en el juego y pulsa A.
3. **Cierra Steam del todo**, también el icono junto al reloj: puede quedarse con el mando.
4. **Prueba con cable.** Si así funciona, el problema es del Bluetooth: borra el mando de la lista de Bluetooth, apaga y enciende el Bluetooth y emparéjalo otra vez.
5. **Actualiza el mando.** Los de Xbox se actualizan con la aplicación Accesorios de Xbox, en Windows (con cable) o en la consola. Un mando que se conecta y se desconecta sin parar suele arreglarse así. Después hay que volver a emparejarlo.

### En Linux

**Brave, Chrome o Chromium instalados como Flatpak** (lo normal si vienen de la tienda de aplicaciones de Mint, Fedora y otras) no suelen ver ningún mando, ni por cable ni por Bluetooth, hasta que se les da permiso. Para saber si es tu caso, abre `brave://version` y busca la ruta del ejecutable: si empieza por `/app/`, es Flatpak. Se arregla una sola vez, en la terminal (la orden también se puede copiar en **Ajustes → Mando** mientras no haya mando):

```bash
flatpak override --user --filesystem=/run/udev:ro com.brave.Browser
```

Para los otros, cambia el final por `com.google.Chrome` u `org.chromium.Chromium`. Luego **cierra el navegador del todo y ábrelo con el mando ya encendido**: en Flatpak no se entera de los que se conectan después. Para quitar el permiso, la misma orden con `--nofilesystem=/run/udev`.

**Brave como Snap:** `sudo snap connect brave:joystick` y vuelve a abrirlo.

**¿Lo ve el sistema?** Con el mando encendido, escribe `ls /dev/input/js*`. Si dice que no existe, el fallo está antes del navegador:

- La luz parpadea aunque ponga «conectado»: el emparejado se quedó a medias. Bórralo de la lista de Bluetooth y repítelo.
- Mandos de Xbox One S antiguos que no llegan a conectar: `echo 1 | sudo tee /sys/module/bluetooth/parameters/disable_ertm` y vuelve a intentarlo. Se deshace al reiniciar.

No hace falta instalar controladores: Linux ya trae los de Xbox y PlayStation.

## Si los botones salen cambiados

En **Ajustes → Mando**, «Probar botones» enciende en un dibujo lo que se pulsa. Si no coincide, usa «Asignar botones»: el juego los va pidiendo uno a uno, deja probarlos al acabar y se acuerda de ese mando. Para dejarlo a medias, mantén un botón pulsado. Pasa sobre todo con mandos poco corrientes. En Linux, los navegadores más fiables para esto son Brave, Chrome, Chromium y Edge.

Si aun así no va, «Copiar informe» da un texto con lo que ve el navegador (mando, botones y ejes), útil para avisar del fallo. No lleva datos personales.

## Otras cosas

- **No se oye nada al empezar con el mando:** en Firefox antiguo el sonido no arranca hasta la primera tecla o clic. Pulsa una tecla una vez.
- **La mira se mueve sola:** sube la zona muerta de esa palanca en Ajustes → Mando.
- **No vibra:** por Bluetooth depende del sistema y del navegador, y Firefox en Linux no vibra. El resto del juego funciona igual.
- **Se apaga o se corta:** la partida se pone en pausa sola. Enciende el mando y pulsa A para seguir.
- **Volver al teclado y al ratón:** basta con usarlos; el juego cambia solo, en mitad de la partida también.
