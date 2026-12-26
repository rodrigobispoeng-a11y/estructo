## 29/11/2026 — Q.5j3 Fusco A e B pela leitura do TQS

- Item: Q.5j3 (depois da rodada dos blocos D-247 e do CT-B3 no TQS V26).
- `blocos/fusco.py`: `leitura="TQS"` (padrão) com as fórmulas da página id 3870: x do A pela fórmula fechada (ρ, fyd,
  γn; limite tg θ1 = 2), x do B por γn·Nd a 0,20·fcd com espraiamento a 45°, x ≤ 0,5·h, z = d − x/2, área ampliada
  limitada a 0,85 do lado do bloco, estaca ≤ 0,9·min(fck; 18 MPa)/1,4, θ = arctg(z/c) entre 33,7° e 63,4°. A leitura
  do livro (Q.5j2) continua como `leitura="livro"`.
- `comparacao.armadura_fusco(..., leitura, d_linha)`: d = h − d' como no B1; visualizador e roteiro passam o d'.
- CT-B3: Fusco A 18,25 e B 18,61 cm² (retangular, d 0,728) contra 18,63 e 18,96 do TQS (fyk do TQS em kgf, 2 %).
- Testes: `tests/test_blocos_fusco_tqs.py` (5, conta à mão com as fórmulas; TQS como conferência);
  `test_blocos_fusco` na leitura do livro; roteiro D-247 regerado.
- Dúvidas: D-703 atualizada; D-704 nova (γn = 1,2 na armadura dos blocos).
- Pendências: resposta do cartão (leitura TQS × livro), D-704, padrão da seção do pilar (D-702 × «retangular» do TQS),
  B3 com 5 estacas abaixo do TQS (CT-B2-h80: estaca central leva carga direto).
