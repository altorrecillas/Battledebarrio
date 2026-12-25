"""Muros, zócalos, ladrillo, teja, madera, chapa y gunita de Albanchez. Los ids son contrato: la geometría ya los usa.

Todas las fuentes son propias (tools/world/albanchez/texturas/muros.py): relieve en metros → normal, oclusión, altura y color. `pom` es la
profundidad real de ese relieve. El color va ya medido (sin `lum`); COLOR_0 solo puede oscurecer, así que las bases son claras. Qué
tinte poner en cada sitio: docs/maps/albanchez/MATERIALES.md.
"""
MATERIALS = {
    # enlucido encalado a mano, irregular, con muchas capas (tinte para los pocos muros crema u ocres)
    'alb_cal':             dict(src='albm_cal', antitile=True, tile=3.0, res=2048, surface='plaster', tint=True, rough=1.0, normal=1.0, like='plaster', contrast=1.0,
                                detail='plaster', detailTile=0.42, detailStrength=0.7),
    # cal vieja con desconchones que dejan ver el revoco gris, el barro y la piedra
    'alb_cal_vieja':       dict(src='albm_cal_vieja', antitile=True, tile=4.3, res=2048, surface='plaster', tint=True, rough=1.0, normal=1.0, like='plaster_old', contrast=1.0,
                                pom=0.0045, detail='plaster', detailTile=0.42, detailStrength=0.7),
    # mampostería encalada: la piedra se adivina bajo la cal (foto 039)
    'alb_mamposteria_cal': dict(src='albm_mamposteria_cal', antitile=True, tile=3.9, res=2048, surface='plaster', tint=True, rough=1.0, normal=0.85, like='plaster', contrast=1.0,
                                pom=0.030, detail='plaster', detailTile=0.42, detailStrength=0.7),
    # zócalo de cemento proyectado, muy rugoso (el tinte da los grises oscuros y los ocres)
    'alb_zocalo':          dict(src='albm_zocalo', antitile=True, tile=1.15, res=1536, surface='concrete', tint=True, rough=1.0, normal=0.75, like='concrete', contrast=1.0,
                                pom=0.0045, detail='concrete', detailTile=0.45, detailStrength=0.6, wear=dict(dirt=0.42, streak=0.32, damp=0.6, salt=0.10)),
    # (el grano mide 4-6 mm: a 2,1 m por repetición salía de centímetro y medio, como escoria; con `wear` propio porque el churretón blanco y negro del hormigón se comía el color)
    # zócalo de lajas de pizarra con junta ocre
    'alb_laja':            dict(src='albm_laja', tile=2.9, res=1536, surface='concrete', tint=True, rough=1.0, normal=1.0, like='stone', contrast=1.0,
                                pom=0.015, detail='stone', detailTile=0.38, detailStrength=0.7, wear=dict(dirt=0.42, streak=0.32, damp=0.6, salt=0.10)),
    # mampostería vista de esquisto pardo-gris con mortero claro (iglesia, carretera, contención)
    'alb_esquisto':        dict(src='albm_esquisto', antitile=True, tile=3.3, res=1536, surface='concrete', tint=True, rough=1.0, normal=0.8, like='stone', contrast=1.0,
                                pom=0.014, detail='stone', detailTile=0.38, detailStrength=0.7),
    # ladrillo tosco rosado-ocre con llaga ancha de cal (iglesia y ayuntamiento): 36 hiladas de 7 cm; lo ancho no repite trama
    'alb_ladrillo':        dict(src='albm_ladrillo', antitile=[36, 36], tile=2.52, res=1536, surface='brick', tint=True, rough=1.0, normal=1.0, like='brick', contrast=1.0,
                                pom=0.014, detail='clay', detailTile=0.33, detailStrength=0.7),
    # teja árabe vieja: parda, ocre y gris, con líquenes. 12 calles de 23,5 cm × 8 hiladas de 35 cm; la V baja hacia el alero
    'alb_teja':            dict(src='albm_teja', antitile=[12, 8], tile=2.82, res=1536, surface='tile', tint=True, rough=1.0, normal=1.0, like='roof_tiles',
                                pom=0.075, detail='clay', detailTile=0.33, detailStrength=0.6),
    # madera vieja barnizada de puerta: tablas verticales de 22 a 30 cm (el tinte da el castaño oscuro)
    'alb_madera':          dict(src='albm_madera', tile=2.1, res=1536, surface='wood', tint=True, rough=1.0, normal=1.0, like='wood_door'),   # sin `detail`: el de madera lleva la veta tumbada y cruza la de las tablas
    # chapa pintada de portón o puerta: casi blanca y sin color (media 0,78), el tinte es la pintura tal cual. Sustituye a metal_paint, que salía casi negra
    'alb_chapa':           dict(src='albm_chapa', antitile=True, tile=1.9, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0, like='metal_paint', contrast=1.0),
    # hormigón proyectado del gran muro de la carretera: pardo, árido a la vista y lenguas claras en diagonal (fotos 040 y 055)
    'alb_gunita':          dict(src='albm_gunita', antitile=True, tile=3.3, res=1280, surface='concrete', tint=True, rough=1.0, normal=0.85, like='concrete', contrast=1.0,
                                pom=0.017, detail='concrete', detailTile=0.45, detailStrength=0.7),
}
FLAT = {}
