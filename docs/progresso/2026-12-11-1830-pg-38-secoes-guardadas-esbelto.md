## 11/12/2026 — PG.38: seções do arranjo que passou guardadas no lance esbelto

Fatia da frente «Processamento quase instantâneo», empilhada no PG.37 (#1399). No perfil do P21 da OBRA-3, metade do
tempo era a uniformização entre lances, que refaz a busca do arranjo com outro filtro. Desde o VI.10d7 o arranjo que
já passou guarda os aproveitamentos das seções e não refaz a verificação; no lance esbelto (método geral, D-1842) as
seções dependem da armadura e eram refeitas (o método geral inteiro) a cada nova busca.

O que mudou (o mesmo resultado, bit a bit): `arranjos.menor_arranjo` guarda, no lance esbelto, também as seções e o
Nd do arranjo que passou, junto com os aproveitamentos; a nova busca com os mesmos argumentos usa as mesmas seções
(a mesma função com os mesmos argumentos). No N-M-1/r não guarda (memória).

Medida (OBRA-3, pórtico guardado, 1 processo, P9, P13 e P21): 795 → 757 s com o PG.37; resultados IGUAIS.
Testes: `test_pilar_recusas_guardadas_pg22.py`, `test_pilar_parede_previa_vi10d7.py` e os de uniformização e arranjos.
