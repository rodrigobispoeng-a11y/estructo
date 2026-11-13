## 12/11/2026 — P.6a: cores e hachuras do detalhe da sapata (pedidos do Eng. Rodrigo, 16h08)

- Pilar em planta cheio de cinza (`#808080`, opaco; cor 8 no DXF do SapataCalc), na sapata e na viga alavanca; o DXF
  exportado leva a cor própria da hachura (`dxf_documento`).
- Concreto magro em linhas a 45° a cada 1,2 mm de papel, como linhas de verdade (iguais na tela e no DXF; 84 linhas no
  S1 de referência, como o arquivo do app), em vez da hachura de padrão da tela.
- Impressão (Ctrl+P, esquema de plotagem padrão): os níveis das barras (211, 220, 239) saem em azul `#0000FF`
  (SAP-ARMADURA é cor 5 no DXF de referência). As camadas do DXF seguem com a cor do número do nível (D-136); o
  refinamento das penas fica para o F.5, como o Eng. Rodrigo indicou ("vamos refinando").
- S8 de referência (16h20): só a barra sai em azul; a linha de distribuição e os textos do ferro saem na pena das
  cotas (nível 221, preto) na impressão (`documento_vista`), as barras cortadas (224) em preto, e as cotas do croqui
  passaram ao nível 221.
- Teste: `test_pilar_cinza_magro_em_linhas_e_ferro_azul_na_impressao`. Capturas `docs/capturas/P.6a-cores-impressao-antes.png`
  e `-depois.png`.
