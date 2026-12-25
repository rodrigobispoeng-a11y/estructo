## 24/12/2026 — SE.3f2 Vigas de rigidez da sapata

- A sapata reta aceita vigas de rigidez de borda a borda, lançadas em Fundações › Vigas de rigidez: tabela com direção, posição e seção, prévia em planta e
  «Nos pilares», que põe uma em cada eixo de pilar. Aparecem na planta, no 3D e no IFC, com o volume e o peso, inclusive na pressão no solo da rotina de sapatas.
- Na interação solo-estrutura com a sapata flexível, a viga entra na malha com barras próprias. A janela ganhou a aba «Vigas de rigidez», com momento, cortante,
  As e Asw na envoltória de ELU e os diagramas; o relatório, a tabela e as vigas na figura da base. Na sapata rígida entra só o peso, com aviso.
- Oráculos: viga finita em base elástica (Hetényi), volumes e centroides à mão, armadura pelo equilíbrio da seção.
- Revisão independente: corrigidos a malha singular com vigas de borda nas duas direções, a sapata alterada que deixava a viga de fora (agora recusa) e o
  peso das vigas, que não chegava ao motor de sapatas. A ida ao TQS avisa que as vigas não vão.
- Hipóteses na D-2883. Capturas: `tools/bench/capturar_se3f.py`, com «flexível vigas».
- Falta: detalhe na prancha e fôrma (SE.3f2b) e um exemplo do TQS. A carga acima da ruptura do solo (D-2796) segue aberta: a regra do TQS não se deduz do único
  caso medido.
