## 16/12/2026 — IU.F130: vizinhos do recorte 3D por índice de caixas

Frente do modelador (metas avançadas). Com o 3D à vista, cada comando chama `Cena3D.aplicar`, que procurava os
vizinhos do recorte (`encontros.vizinhos`) montando a lista dos ~25,6 mil prismas da OBRA-7 (23 mil cubetas) e
percorrendo-a em Python. No programa (LAZER, Planta e 3D, CRON): `_vizinhos` 10 ms no mover de viga e 33 ms no apagar.

**O que mudou:** `encontros.IndiceVizinhos` guarda as caixas (x0, y0, x1, y1, z0, z1) de todos os prismas da cena em
vetor, com o elemento de cada linha e as linhas de cada elemento. `trocar` mata as linhas antigas de um elemento e
acrescenta as novas (compacta quando sobram mais de 30 % de mortas); `vizinhos` faz a mesma conta de `_vizinhos`
(prévia pela caixa unida, depois as caixas que bastam do IU.F127) em vetor, sem laço por prisma. A `Cena3D` monta o
índice na 1ª diferença (~50 ms na OBRA-7, uma vez) e o põe em dia em `aplicar`; `por_elemento` virou propriedade, e
trocá-lo inteiro (montar a cena, a cena montada noutra linha ao concluir, carregar sólidos, copiar outra cena)
descarta o índice.

**Prova:** `tests/test_indice_vizinhos_iu_f130.py`: 400 trocas aleatórias (mudar, apagar, criar, com compactação; cubetas
`<laje>#cubeta:k` sob a chave da laje, prisma repetido, alterados em dobro e embaralhados) com o
resultado igual à definição por extenso (a do teste do IU.F127) e a `_vizinhos`, e o conteúdo do índice igual aos
prismas; na `Cena3D`, o conjunto mandado refazer igual ao da conta por extenso depois de mudar, encurtar e apagar a
viga e mexer no pilar, e o índice descartado ao montar a cena. Mutações pegas: sem pôr o índice em dia, dono da linha pela
chave em vez do `elemento_id` (achado do revisor), compactação deslocada. Na obra real, `tools/bench/indice_vizinhos.py` (novo): 210 elementos do LAZER (vigas, lajes e pilares), 0
diferentes, antes e depois de trocar as lajes no índice; conta de antes P50 3,9 (máx 34) → índice 0,3 (máx 12) ms.

**Tempos** (LAZER, `medir_modelador` 3d, A/B alternado × main, 2 rodadas, n = 12, P50 de `Cena3D.aplicar`): mover
viga 13/14 → 3/3, grip 12/11 → 4/4, apagar 25/34 → 18/16 ms. Os totais com o 3D à vista na nuvem seguem dominados pelo
VTK por software (100–150 ms, ruído alto).

Pendências (fila): o resto do apagar no 3D (laje nervurada refeita: as ~2.800 caixas das cubetas antes e depois),
pintura C++ das cubetas na planta (~15 ms na repintura inteira), refs do snap no 1º movimento 8–16 ms.
