## 15/12/2026 — VI.11z3 carga da laje maciça na grelha pela largura da malha (D-2324)

- Grelha: na laje maciça, cada barra leva p·b/2 pela largura b da seção dela (o espaçamento da malha, também na linha
  junto da face da viga, D-1085) com um fator único por laje que fecha a área, como o FOR*.GRE do TQS V26. Antes, a
  largura tributária cortada na face da viga e o fator linear da D-59 punham até 40 % a mais nas linhas junto das
  vigas com folga grande até a face (V8 da obra-padrão, bordas).
- Critério novo `cargas_laje_pela_malha` (padrão sim; «não» volta à D-59). Fixture `carga_laje_tributaria_antes_d2324`
  nos oráculos antigos (k4b2, k4d, casos ψ, borda livre, D-1085).
- Roteiro novo `tools/bench/gre_tqs_solver.py`: solver independente do .GRE do TQS (reproduz o RSX até a 7.ª casa) e a
  carga que a laje entrega a uma linha de viga, com as cargas do TQS ou as do Estructo.
- Obra-padrão, grelha do Tipo: carga da laje na V8 +2,9 % → +0,7 %; reações dos pilares (acidental) de −5,9…+7,8 %
  para −2,9…+1,7 %.
- Pendência achada: na grelha, a carga distribuída da viga (alvenaria) ainda vai inteira ao trecho deformável (a
  D-2238 só pega no pórtico: o «eixo» da grelha é a soma dos trechos deformáveis); Tipo +1,65 tf no caso permanente.
