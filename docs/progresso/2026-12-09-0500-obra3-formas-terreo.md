## 09/12/2026 — OBRA-3 R02, folha 010: planta de fôrmas do Térreo como a entrega 009

- Carimbo: a planta de fôrmas diz «PAVIMENTO TÉRREO / PLANTA DE FÔRMAS / QUANTITATIVOS/DET. TÍPICO» (entregas 009,
  021 e 029); a armação de vigas segue com o nome do pavimento.
- `tools/emitir_obra.py --arquitetura-pav PAVIMENTO=DXF`: a arquitetura de cada pavimento ao fundo da planta de
  fôrmas (D-1322), como as folhas 009, 012 e 021 da entrega.
- `formas_dxf.arquivo_de_formas`: com duas `FOR<n>` na pasta da planta vale a que tem os arquivos da planta (a
  01-TERREO tinha uma FOR0004.DWG copiada da Superior, que trazia as cotas da Superior).
- `cotas_forma`: ponto medido no prolongamento da face, a até 20 cm (D-1335). Térreo 56 → 95 de 105 cotas.
- Tabela de consumo: pilar só no pé-direito, como o 01-TERREO.LST do TQS (D-1334): 30,97 m² e 1,76 m³ (TQS 30,96 e
  1,76).

Pendências: vigas do Térreo 9,79 m³ contra 10,12 m³ do TQS (nó no pilar, D-747); 10 cotas do Térreo medem pontos que
o modelo não tem.
