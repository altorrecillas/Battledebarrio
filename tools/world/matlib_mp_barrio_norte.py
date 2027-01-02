"""Paredes pintadas del barrio (mismo formato que matlib_mp_muros.py). Salen de miami_platja/texturas/barrio_norte.py. UV0 en metros, V hacia abajo.

Son más claras que `mp_enfoscado` a propósito: COLOR_0 viaja de 0 a 1 y solo puede oscurecer, y con una base de 0,66 todos los cremas y blancos rotos
acababan en el mismo gris. Con 0,82 de media caben los colores hasta '#eae7e0' sin perder el tono. Tinte = color buscado / media de la ficha.

`mp_cal`: muchas manos de cal o de pintura dadas con brocha sobre un revoco hecho a mano. Ni grietas ni desconchones: la vejez la ponen los colores por vértice.
`mp_raspado`: mortero de una capa raspado, de grano vivo.
`mp_repinte`: pintura vieja que salta en lascas y deja ver la mano anterior, y en algún sitio el mortero.
`mp_gotele`: gotelé de interior pintado a rodillo.
`mp_lisa`: pintura lisa de interior (los archivos de `mp_cal`, con el relieve a un tercio).
"""
_D = dict(detail='mp_plaster', detailTile=0.42, surface='plaster', tint=True, rough=1.0, like='plaster', fase2=True, antitile=True)
MATERIALS = {
    'mp_cal': dict(src='mp_cal', tile=3.0, res=1536, normal=0.8, contrast=1.0, detailStrength=0.45, **_D),
    'mp_raspado': dict(src='mp_raspado', tile=2.4, res=1536, normal=0.9, contrast=1.0, detailStrength=0.35, **_D),
    'mp_repinte': dict(src='mp_repinte', tile=3.0, res=1536, normal=1.0, contrast=1.0, sano=0.55, detailStrength=0.55, **_D),
    'mp_gotele': dict(src='mp_gotele', tile=1.5, res=1024, normal=1.0, contrast=1.0, detailStrength=0.25, **_D),
    'mp_lisa': dict(src='mp_lisa', de='mp_cal', tile=3.0, res=1536, normal=0.32, contrast=0.45, detailStrength=0.30, **_D),
}
FLAT = {}
