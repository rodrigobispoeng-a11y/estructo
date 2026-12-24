## 24/12/2026 — VI.11e6: punção da laje lisa perto do bordo, como o TQS

**O que mudou**
- O contorno da punção do pilar de laje lisa passa em volta do pilar inteiro e abre perto do bordo da laje, a meia dimensão do pilar e no máximo a 1,5d dele (D-2736). Antes o bordo
  era posto na face do pilar, com o perímetro reduzido u* (D-490). Critério novo `puncao_laje_contorno_aberto`, «Sim» por padrão.
- O limite de 1,5d entra também no radier (D-2815); nenhum caso medido lá muda.
- Modelo novo para o TQS: `tools/obra_padrao_puncao_tqs.py`, três pisos sem vigas e doze pilares.

**Oráculo:** o desenho da punção do TQS, 12 pilares em três pisos e 111 contornos (`tests/test_puncao_laje_bordo_d2736.py`), e um corte à mão. Dois testes escritos para a D-490 passaram a pedir a regra
antiga pela fixture `puncao_laje_borda_na_face_d490`, com o oráculo igual.

**Revisão independente:** a 1ª rodada reprovou dois pontos, corrigidos com teste: o vazio cercado por lajes vizinhas era ignorado e o pilar interno com abertura mudava de regra sem
motivo. Também: borda desenhada no lugar dela, F·e* e a hipótese de 1,5d na memória.

**Pendências:** VI.11e6b (circular perto do bordo), VI.11e6c (momentos da grelha × TQS), VI.11e6d (contorno C sem momento).
