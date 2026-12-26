// Uniformes que valen lo mismo para todo lo que se dibuja en un pase (el viento, la niebla, los ajustes del mapa…).
//
// Un `uniform()` suelto va al búfer propio de CADA objeto: three lo compara, y si cambia lo vuelve a subir, objeto por objeto y pase por
// pase. Con el reloj del viento eso era subir de nuevo los datos de todas las plantas del mapa, cuatro cascadas incluidas, en cada
// fotograma. En el grupo del pase se sube una vez. Los que cambian de un objeto a otro (onObjectUpdate) no pueden ir aquí.
import { uniform, renderGroup } from 'three/tsl';

export const comun = (valor, tipo) => uniform(valor, tipo).setGroup(renderGroup);
