## 14/12/2026 — VI.11k mesa do negativo no apoio extremo (D-2305)

- O que mudou: no apoio extremo, a mesa da T da armadura mínima do negativo segue o CAD/Vigas do TQS: «a» = o dobro
  da zona de negativos lida nos 13 pontos do vão, cada aba ≤ 0,1·a (`dimensionamento.zona_negativa_extremo`,
  `VigaEntrada.vao_extremo` e `mesa_apoio_extremo`). Critério novo `vigas_mesa_apoio_extremo` (padrão sim); a
  calculadora de viga continua com a mesa do vão.
- Placar 12 da obra-padrão: vigas flexão 195 → 242/280; aço necessário 400 → 447/535; As negativo fora 82 → 35.
- Teste: `tests/test_vigas_mesa_apoio_extremo_d2305.py`. Testes de vigas e fatias rodados (verdes).
- Pendências: V3 de 4 m (BCs do TQS 2 a 4 cm maior); V5 da Transição (Mk mín no ponto 1/12, 153 × 109 kN·m) não
  fecha pela estática do pórtico do TQS (casos de FOR0001.RSX dão −110 kN·m nesse ponto); a investigar.
