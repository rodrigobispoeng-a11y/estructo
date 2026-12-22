## 22/12/2026 — VI.11d2k: blocos de 2 estacas do TRANS-5 e o placar com as D-2444 e D-2445

- **Placar do TRANS-5 (notebook, com #1949 e #1950):** 138 → 69 fora. Das 69 que saíram, 65 são a escolha de barras dos
  pilares que virou informativa (D-2445) e 4 são linhas de vigas; os 9 blocos de 2 estacas continuavam fora.
- **Blocos de 2 estacas (D-2446):** o placar comparava a malha uniforme da treliça, que o detalhe não usa nesses blocos, e o
  TQS limita o nó sob o pilar a 0,85 da largura do bloco. Com o critério `blocos_largura_no_superior` os sete blocos
  conferidos saem a até 0,5 % do BLOCO.LST com as cargas dele.
- Testes: `tests/test_blocos_largura_no_d2446.py`; blocos, fundações, critérios e placar.
- Pendência: placar do TRANS-5 e do TRANS-16 no notebook com este código.
