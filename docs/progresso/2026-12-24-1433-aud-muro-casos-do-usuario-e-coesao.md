## 24/12/2026 — AUD: casos do usuário e coesão no muro

Revisão linha a linha dos muros (pedido do Eng. Rodrigo de 24/12/2026).

- Muro integrado: as combinações com um γ por caso permanente (D-34 do MuroCalc) deixavam de fora os casos de carga criados
  pelo usuário e o ψ0 deles (ponto 1 em aberto da D-469). Agora entram com o tipo e o ψ0 próprios, como no gerador. Sem
  casos do usuário nada muda.
- Texto das hipóteses: dizia que a coesão c' do aterro é sempre desprezada. O muro isolado a considera com Rankine e
  terrapleno horizontal, com a pressão mínima de 5 kPa/m (decisão de 04/11/2026 no MuroCalc, item 8.74). O texto passa a
  dizer isso, e no muro integrado diz que é desprezada, que é o que o modelo faz. O cálculo não muda.
- Testes: 20 combinações contadas à mão, e o texto conferido contra o empuxo com e sem c'.
