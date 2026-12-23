// Huesos auxiliares de los soldados: correctores de hombro, codo, cadera y rodilla (la mitad del giro de la articulación) y giro repartido
// a lo largo de brazo, antebrazo y muslo. Sin ellos la tela se hunde en el codo y la rodilla y la muñeca se retuerce como un caramelo.
// El motor de movimiento nuevo (motion/Motor.js) ya los mueve por su cuenta; esto es para las animaciones con AnimationMixer:
//   const aux = new HuesosAux(bones);      // bones: nombre → Bone, recién clonado (en su reposo)
//   mixer.update(dt); …IK…; aux.update();  // al final, antes de dibujar. ~2 µs por soldado
import { Quaternion } from 'three';

const _q = new Quaternion();
const _r = new Quaternion();

export class HuesosAux {
  constructor(bones) {
    this.lista = [];
    const pon = (nombre, sigue, k) => {
      const b = bones[nombre], s = bones[sigue];
      if (b && s) this.lista.push({ b, s, k, inv: s.quaternion.clone().invert(), rep: b.quaternion.clone(), propio: nombre.startsWith(sigue.slice(0, -2)) });
    };
    for (const l of ['l', 'r']) {
      pon(`corr_shoulder_${l}`, `upperarm_${l}`, 0);
      pon(`corr_elbow_${l}`, `lowerarm_${l}`, 0);
      pon(`corr_hip_${l}`, `thigh_${l}`, 0);
      pon(`corr_knee_${l}`, `calf_${l}`, 0);
      pon(`upperarm_twist_01_${l}`, `upperarm_${l}`, -0.6);            // el hombro no gira: deshace buena parte de la torsión del brazo
      pon(`thigh_twist_01_${l}`, `thigh_${l}`, -0.6);
      pon(`lowerarm_twist_01_${l}`, `hand_${l}`, 0.34);                // el antebrazo acompaña a la mano
      pon(`lowerarm_twist_02_${l}`, `hand_${l}`, 0.67);
    }
  }

  update() {
    for (const h of this.lista) {
      if (h.k === 0) {
        _q.copy(h.s.quaternion).multiply(h.inv);                       // giro respecto al reposo, en el espacio del padre
        h.b.quaternion.identity().slerp(_q, 0.5).multiply(h.rep);
        continue;
      }
      if (h.propio) _q.copy(h.inv).multiply(h.s.quaternion);           // en el espacio del propio hueso
      else _q.copy(h.s.quaternion).multiply(h.inv);
      const w = 2 * Math.atan2(_q.y, _q.w);                            // torsión alrededor del hueso (+Y)
      const a = Math.atan2(Math.sin(w), Math.cos(w)) * h.k * 0.5;
      _r.set(0, Math.sin(a), 0, Math.cos(a));
      h.b.quaternion.copy(_r).multiply(h.rep);
    }
  }
}
