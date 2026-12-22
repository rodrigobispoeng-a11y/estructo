## 22/12/2026 — VI.11d2i: blocos de 7 a 24 estacas como o TQS e a escolha das barras dos pilares no TRANS-16

- **Blocos B2 e B5–B7 (D-2444):** o TQS usa o método CEB-FIP de 7 a 24 estacas e lista o total da direção; o placar o
  comparava com uma linha de estacas e o Estructo armava pela treliça. Agora `fundacoes/blocos/ceb_tqs.py` calcula como o
  TQS (critérios `blocos_tirante_7_24` e `blocos_ceb_mult`) e o placar compara total com total. Os quatro blocos saem a
  até 0,3 % do BLOCO.LST com as cargas dele.
- **Pilares, 335 linhas «Dimensionamento» fora (176 de barras, 159 de estribo):** medido no notebook com
  `tools/bench/pilares_escolha_tqs.py` (TRANS-5 e TRANS-16):
  - o estribo diferente acompanha a bitola longitudinal em TODOS os casos (36 de 36 e 160 de 160); com a mesma bitola
    longitudinal o estribo é igual ao do TQS (a tabela da D-2062 e o 12φ da 18.4.3);
  - o aço necessário é o mesmo (soma do TRANS-16: 3083 cm² no TQS × 3093 no Estructo; TRANS-5: 695 × 704): só muda o
    arranjo escolhido (ex.: P1 40 × 40, 10 ø10 × 4 ø16);
  - soma do aço adotado com a prumada (SELEC): TRANS-5 868 × 867 cm²; TRANS-16 3487 × 3552 (+1,9 %).
- **Achado para a fila:** o TQS aceita arranjo com até cerca de 2 % menos que o «As nec.» dele (P2 L4: 12,27 × 12,3; P7
  L3: 22,09 × 22,5); o Estructo sobe um par de barras nesses lances. E no P7 e no P8 o Estructo escolhe 26 a 36 ø10 onde
  o TQS usa 16 a 22 ø12,5.
- Testes: `tests/test_blocos_ceb_tqs_d2444.py`; blocos, fundações, critérios e memorial de fundações.
- Pendência: placar do TRANS-5 e do TRANS-16 no notebook com este código.
