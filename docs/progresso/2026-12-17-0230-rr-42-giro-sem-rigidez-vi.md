## 17/12/2026 — RR.42: nó de laje do Modelo VI só com barras colineares sem torção fica com o giro preso

Frente «Cortar o tempo do processamento global (8)», item 1 da fila final (pórtico da OBRA-7 que não montava).

**Causa:** o pórtico da OBRA-7 (importada em 16/12) acusava «grau de liberdade sem rigidez» em RY de 13 nós das
nervuradas L505 (07-TIPO-01) e L902 (11-TELHADO). São nós da malha na face da viga só com a barra da malha em Y (a
`malha_y` e a `malha_y_plastificada` até o eixo da viga), e a barra de laje não tem torção (fJ = 0, como o TQS): o giro
em torno de Y não tem rigidez nenhuma. A grelha já prende esse giro desde 14/12 (`grelha._Gerador.giros_sem_rigidez`,
com a mesma obra), mas o Modelo VI (`modelo_vi.incorporar_lajes`) cria os nós de laje no pórtico com os 6 GL ativos.
Não veio do #1744 (D-2352): o pórtico falha igual no commit anterior.

**O que mudou:** `modelo_vi._giros_sem_rigidez` aplica a mesma regra aos nós de laje que o pórtico ganha da grelha: só
barras colineares em X ou Y, sem torção em nenhum conjunto (ou liberada na ponta), sem vínculo → o giro em torno das
barras fica inativo. Num pórtico que já montava nada muda (um nó assim deixa a matriz singular, então ele não existe
lá); o giro preso não tem rigidez nem recebe momento das barras.

**Medida (nuvem, OBRA-7):** o global passa a ter pórtico: sem erros, 408 vigas, global 1.198 s (pórtico 110 → 609 s,
duas resoluções de ~175 e ~210 s com as lajes no pórtico; antes 350 s porque o pórtico falhava e as plantas seguiam
sem ele). Vigas 9cb77355ea11 (novo, com o pórtico), documentos 44136fa355b3.

**Prova:** `tests/test_vi_giro_sem_rigidez_rr42.py` (o giro preso só no nó novo e só no eixo das barras; com torção
nada muda; oráculo de estática: barra pendurada sem carga não muda deslocamentos nem reações, e sem a regra o pórtico
acusa mecanismo), `test_modelo_vi_montagem.py`, `test_vi_laje_no_pilar_d1817.py`, `test_vi_ligacao_p1_d1972.py`,
`test_vi_viga_no_plano_d1560.py`.
