## 09/12/2026 — OBRA-3 R02, folhas 019/020: lajes do Superior com o detalhamento do TQS

- Recomendação do cartão de 09/12/2026 («Dados do TQS, desenho do Estructo», aguarda a resposta do Eng. Rodrigo): a
  planta importada com treliçadas usa as vigotas que o TQS detalhou. Antes a folha misturava os ferros e a tabela de
  aço do TQS com as vigotas do nosso cálculo (VT101A 15 × 16 no TQS) e L108/L113 saíam com tarja.
- `estructo/tqs/vigotas_tqs.py`: lê TRETAB (tabela de vigotas: tipos, LapE/Liv/LapD, Ltot e adicional com os
  comprimentos do TQS), TABENC (relação e estimativa de blocos) e a ARP (posição de cada vigota, apoios, letras dos
  blocos, nomes das lajes). A importação grava em `armadura_lajes_tqs["inferior"]["vigotas_tqs"]`.
- Fabricação, tabela de vigotas, aço das vigotas e blocos com os dados do TQS (iguais à entrega 017/018); a planta de
  montagem desenha as 109 vigotas do TQS; a laje que o TQS detalhou não leva a tarja «não detalhada»/«impossível».
- Distribuição como a entrega: a fabricação em colunas equilibradas na altura toda (11 e 10); a tabela de vigotas vai
  para a negativa, com o aço das vigotas e os blocos lado a lado embaixo dela (antes a negativa transbordava numa 3ª
  folha).
- Pendências: nomes de vigas e pilares na planta de lajes (a entrega não tem), letras dos blocos em círculo, título em
  maiúsculas com «1X», blocos de L108/L113 na negativa, posição do detalhe de parede.
