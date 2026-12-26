## 26/12/2026 — VI.11g7: obra-padrão de concreto de alta resistência (EST-OP-CAR; D-3685 a D-3689, revisão da D-2366)

Item: VI.11g7 (`docs/roadmap/23-vi.md`).

- **Obra nova no TQS V26.8:** `tools/obra_padrao_car_tqs.py`. Pilares em C70 embaixo e C50 em cima, vigas e lajes em C50, sapatas em C40, CAA III. Vigas e lajes acima de C50
  o TQS não grava (D-3685), e ficam sem comparação.
- **Placar:** 195 → 34 linhas fora em 3.541. Esforços dos pilares 384 de 384 no pórtico elástico e no VTN; vigas com esforços 408 de 408, reações 192 de 192, cisalhamento 204 de 204
  e flexão 203 de 204. Das 34, 21 são a escolha de estribo e arranjo (detalhamento livre) e 8 o equilíbrio (0,17 a 0,41 %, dentro da meta de 1 %).
- **Erro de cálculo no pórtico (D-3687):** com o fck dos pilares diferente entre as plantas, o concreto do 1º lance ia até o topo. Agora cada lance leva o da planta a que chega.
- **Leitura da pasta (D-3687):** fck dos pilares por planta e cobrimento de pilares e sapatas saem das listagens do TQS.
- **Momento das sapatas (revisão da D-2366):** a leitura de 20/12 (S1 recuada do colar e pressão bruta) só valia para o balanço de 60 cm. As 59 sapatas de cinco obras fecham com a
  S1 do CEB-70, a pressão líquida e o γn = 1,20 do TQS; o Estructo estava até 8 % abaixo nas sapatas maiores. Critério `sapatas_gama_n`.
- **Mínima das sapatas (D-3688 e D-3689):** pelo momento mínimo da seção real, com piso de 0,15 %, e a largura da plataforma em y nas duas seções, como o TQS.
- **Pilares acima de C40 (revisão da D-2431):** ηc, εc2, εcu e n saem da classe (C70), e não do fck convertido de kgf/cm² (68,65 MPa); o Estructo pedia 7 a 10 % menos aço que o
  TQS no P2, P3 e P7, contra a segurança. Na comparação, o arranjo do TQS leva o estribo dele no recuo das barras (revisão da D-2453).
- **Outros:** barra levantada no degrau com o concreto do grupo II; rigidez secante mais rápida com o mesmo resultado; sapata sob pilar circular na ida ao TQS (D-3686).
- **Sem piora:** EST-OBRA-PADRAO, GEOMETRIA-2, LAJES-UNI2, NIVEIS e CARGAS-16B repetidas, com as mesmas linhas fora; sapatas a até 1,6 % e, na CARGAS-16B, pilares a até 2,0 % (eram 2,6 %).
- **Restam cinco linhas de aço:** P2 e P3 no 1º lance (3,3 e 3,9 % abaixo; a tolerância do item 13 é 3 %);
  V7 do Piso 1 (5,6 % com o mesmo momento); S6 em x e y (no TQS o pilar circular vai como quadrado de 60 cm; +7 %, a favor da segurança).
- **Recalcular:** pilares acima de C40; projetos com fck de pilares próprio em alguma planta; sapatas isoladas rígidas em que a flexão governa; sapatas acima de C30 (a mínima diminui).
- **Fila:** ηc de vigas, lajes, sapatas e blocos acima de C40 pela classe; γn no cortante e na compressão diagonal da sapata; seção de pilar acima de C50 no núcleo Rust (hoje cerca de 6 min em Python); bloco sob pilar circular na ida.
