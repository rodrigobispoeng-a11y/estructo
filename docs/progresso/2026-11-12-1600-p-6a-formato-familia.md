## 12/11/2026 — P.6a: formato da família no detalhe da sapata (pedido do Eng. Rodrigo)

- Pedido do Eng. Rodrigo (12/11/2026, com o DXF `armadura-S1.dxf` do SapataCalc): o detalhe de armadura da sapata não
  saía igual ao da referência. Comparação: quantidades, comprimentos, espaçamentos, trechos e coordenadas já eram iguais
  (N1 31 C/9,5 C=276, N2 19 C/10,5 C=374, resumo 157 m e 151 kgf); a diferença era só de formato.
- Corrigido (opção «formato da família» da D-149, ligada na aplicação de sapata e de viga alavanca):
  - faixa de distribuição com setas abertas e traços nas pontas e o texto «31 N1 C/9,5» do lado de fora;
  - chamada completa da barra no croqui («31 N1 ø 12,5 C/9,5 C=276») e vírgula decimal;
  - ponto cheio na chamada da planta;
  - título «S1» a 4,8 mm com «(ESCALA 1:50)», títulos de corte a 2,8 mm e letras de corte a 2,4 mm;
  - tabela de ferros no modelo do app (cabeçalho de três linhas com COMPRIMENTO UNIT/TOTAL e unidades, linha do
    elemento, números à direita) e resumo de aço («RESUMO DE AÇO», linha de unidades, «Peso Total 50A = 151 kgf»
    dentro da grade, sem linha de perdas), com as medidas do DXF de referência;
  - nota «Aço CA 50».
  - `ferro_desenho` (`formato`), `relacao_ferros` (`TabelaFerros.formato`, `desenho_tabela_familia`,
    `desenho_resumo_familia`), `sapata_desenho`, `alavanca_desenho`, `dxf_documento` e a vista 2D. O formato do
    Estructo continua o padrão dos outros desenhos.
- Diferenças que ficam (D-157): a fonte (Arial no app, Romans no Estructo) e a nota «Envoltória das combinações de
  cálculo», que depende do cálculo da sapata (o Estructo ainda não dimensiona).
- Testes: `test_formato_da_familia_como_o_dxf_de_referencia` e `test_tabelas_no_formato_da_familia` (oráculo: o DXF
  de referência, sapata 200×300, h 90/50, ø 12,5) e os textos novos nos testes da sapata e da viga alavanca.
- Capturas: `docs/capturas/P.6a-formato-familia-antes.png`, `-depois.png` e `-referencia.png`.
- Pendências (revisão): o DXF reaberto traz as tabelas no formato da família mas os ferros no do Estructo (o formato
  do documento não vai no XDATA); documento de sapata gravado antes desta mudança abre no formato do Estructo até o
  primeiro campo alterado.
