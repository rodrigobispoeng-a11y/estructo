## 22/12/2026 — VI.11d2l: blocos de 6 estacas do TRANS-16

- **Placar do TRANS-16 (notebook, com #1949 e #1950):** 424 → 80 fora. Pilares «Dimensionamento» 335 → 5, quase tudo pela
  D-2445 (escolha de barras informativa); fundações 13 → 6.
- **Blocos 3 × 2 (D-2447):** com três colunas de estacas o nó da biela do TQS fica a ap/3 do eixo do pilar, e não a ap/4. Sete
  blocos conferidos a até 0,6 % do BLOCO.LST com as cargas dele; fecha também o B4 da obra-padrão em x.
- A sexta linha, o B2 em y (+12 %), é a malha uniforme que a D-2446 já tirou do placar.
- Testes: `tests/test_blocos_no_tres_colunas_d2447.py`; blocos, fundações, critérios e placar.
- Pendência: placar do TRANS-16 no notebook com as D-2446 e D-2447.
- **Correção da D-2446:** o placar do TRANS-5 com o #1955 deu 60 fora e fundações 16/0, mas o B8 ficou sem armadura: o limite do nó
  também encurtava o braço da treliça, que virava mecanismo. O limite agora vale só no MBT, com teste do B8.
