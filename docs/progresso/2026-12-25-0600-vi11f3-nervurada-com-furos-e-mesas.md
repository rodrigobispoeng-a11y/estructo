## 25/12/2026 — VI.11f3: malha da nervurada com furos e mesa das vigas no Modelo VI, como o TQS (OBRA-7)

**O que mudou**
- D-2934: a nervurada bidirecional com furos fora do caso da moldura é dividida em tiras pelas faces das cubetas e pelas bordas dos furos, como o
  superelemento do TQS; a linha chega à viga na borda do furo e não corre dentro da viga do poço; a mola G11 da barra curta sai no eixo dela.
- D-2933: o intereixo da nervurada importada vem dos blocos lançados.
- D-2935: no Modelo VI a viga ao lado da nervurada de capa ≥ 5 cm tem mesa; a largura máxima do trecho («INE») é respeitada; a laje plana com o
  recorte da rampa não perde a mesa nem a inércia lateral das vigas.
- D-2994: «TRANSIC» no LDF (viga de transição «sim») entra na importação como «Sempre». Sem isso a TRANS-5 tinha 94 grandezas fora da meta; agora nenhuma.

**Oráculos:** larguras, eixos e trechos lidos nos superelementos do TQS V22 e no .GRE do EST-OP-LAJES; seções T à mão; laje pequena contada à mão.
Revisão independente em duas rodadas; os achados (mesa «Máxima» com «INE», rampa em L, testes que não provavam a regra) estão corrigidos.

**Placar da OBRA-7 (processamento completo, medido antes da junção com a main):**

| | antes | depois | TQS |
|---|---|---|---|
| Esforços na meta | 1.790 de 3.884 | 1.960 | |
| Reações na meta | 301 de 1.252 | 306 | |
| Aço necessário na meta | 219 de 543 | 230 | |
| γz na meta | 4 de 4 | 4 de 4 | |
| V905, M− (kN·m) | −227 | −144 | −131 |
| V605 / V608, M− (kN·m) | −221 / −223 | −206 / −207 | −199 / −197 |
| V816, V no P12 (kN) | 72,9 | 64,7 | 49,4 |
| V718, V no P12 (kN) | 83,4 | 75,1 | 57,1 |

Pioram o cortante do primeiro trecho da V903 (Telhado, −16 → −177 kN, TQS −17), da V620 (Tipo 02) e da V316 (Garagem). O aço detalhado por elemento
não foi comparado nesta rodada. LAJES, TRANS-5 e TRANS-16 sem mudança.

**Pendências:** V903, V620 e V316 acima; VI.11f6, escada no pórtico do Modelo VI: resolvendo o próprio modelo do TQS sem a escada, o cortante da V816 e da V718 no P12 sobe
cerca de 7 kN. Reprocessar edifícios no Modelo VI com nervurada bidirecional com furos ou com viga ao lado de nervurada de capa ≥ 5 cm.
