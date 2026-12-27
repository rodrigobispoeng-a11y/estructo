## 27/12/2026 — REV (3D): teste dos marcadores da consistência com o marcador à vista

O teste lento `test_marcadores_na_planta_no_3d_e_nas_ocorrencias` falhava na main desde o lote de 27/12 02h27 UTC. A causa é o
#2748: o marcador «!» escondido atrás de outra peça deixou de pegar o clique, de propósito. O teste clicava no marcador da
V99 (3,10 m) pela câmera inicial, com a laje da repetição do Tipo (5,88 m) na frente. Como é lento, só roda na main, depois da fila.

**Mudou só o teste**: a câmera fica entre os dois pisos (olho a 4,50 m), com o marcador à vista; as conferências são as mesmas.

**Pendência**: o programa decide se o marcador está à vista pelo centro dele; quando só um canto aparece, o clique nesse canto vai para
a peça.
