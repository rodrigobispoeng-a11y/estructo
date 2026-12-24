## 24/12/2026 — AUD: dente do muro integrado no deslizamento

Revisão linha a linha dos muros (pedido do Eng. Rodrigo de 24/12/2026).

- `analitico/estabilidade_muro.py`: no muro integrado ao pórtico com dente, o passivo ia da superfície do solo à frente até
  o fundo do dente e o empuxo ativo parava no fundo da base, contra a segurança. Passa a valer o mesmo do muro isolado
  (D-31 e D-38 do MuroCalc): passivo só entre o fundo da base e o do dente, com o solo acima do topo da base como
  sobrecarga, e ativo até o fundo do dente, só no deslizamento.
- No muro do teste (3 m, dente de 0,40 m, 1 m de solo à frente) o FS cai de 2,37 para 1,33 (mínimo 1,50).
- Quem é afetado: muro integrado, com dente e com o topo travado pela laje. Sem travamento, a Central já mostrava o pior
  entre o modelo e o cálculo isolado (D-380), que estava certo.
- Testes: contas à mão no cabeçalho de `test_muro_aterro_s7h.py` (FS, ativo e repouso, água, sobrecarga) e o passivo igual ao do
  motor do muro isolado.
- D-364 atualizada.
