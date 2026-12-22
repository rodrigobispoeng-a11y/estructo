## 13/12/2026 — Editor de vigas: aba «Viga» com o grupo «Calculadoras»

- Pedido do Eng. Rodrigo (13/12/2026, 20h41 UTC): no editor de armaduras de vigas, as calculadoras relacionadas de
  fácil acesso como no editor de vigas do TQS (grupo «Calculadoras» da aba Geral do EAG); as calculadoras continuam
  as do Estructo (não copiar o layout do TQS).
- Aba nova «Viga» no editor do detalhe de viga: o grupo «Viga» (furos, faixas, bitolas), que saía recolhido no fim da
  aba Armaduras, e o grupo «Calculadoras»: «Flexão, cortante e torção» (calculadora de viga) e «Flexão composta»
  (seção oblíqua), mais «Viga protendida» na viga protendida. O atalho abre a calculadora já com bw, h, fck e
  cobrimento da viga do detalhe.
- Conferência no TQS V26 (V1 do EST-VPRO, editor de vigas): cortante (4 casos) e torção (1) iguais ao Estructo;
  tabela na pasta calculadoras-tqs do projeto.
- Teste: `tests/test_editor_viga_calculadoras.py`.
