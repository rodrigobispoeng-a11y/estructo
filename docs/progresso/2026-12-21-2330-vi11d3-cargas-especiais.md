## 21/12/2026 — VI.11d3a/b: modelo-padrão de cargas especiais × TQS (redutor, empuxo no subsolo, vento forte)

- Pedido do Eng. Rodrigo (21/12/2026, frente «Cargas especiais contra o TQS»): modelo novo com redutor de sobrecarga,
  empuxo no subsolo e vento forte num prédio alto. `tools/obra_padrao_cargas_tqs.py` (`--tipos N`, padrão 16): malha
  4 × 2 vãos de 6 m, Fundação, Subsolo, Térreo, 16 tipos (Tipo 1/2/3) e Cobertura (20 pavimentos no TQS, o limite do
  notebook); empuxo em repouso do Subsolo (K0 0,5, 18 kN/m³, 6 m, sobrecarga 10 kN/m² no aterro) em três faces;
  redutor por pavimento (0,6/0,4/0,2 de baixo para cima); vento V0 45 m/s, categoria II, classe C, a partir do Térreo.
- D-2450: a ida não levava o redutor de sobrecarga. Agora o pacote leva `redutor_sobrecarga` por planta (com o critério
  `cargas_reducao_sobrecarga` ligado) e a ponte liga `iredacid` e grava `SetLiveLoadReduction` por piso. Conferido no
  TQS: o quadro «Fatores de redução de sobrecarga por piso» do EST-OP-CARGAS-16B sai com os 20 pisos iguais aos do
  Estructo. No TQS V25 o quadro está no ESPACIAL/PORFOR.LST (não há FLCARRPO.LST): a volta lê os dois.
- 1ª montagem (linha de empuxo sobre o eixo das vigas de borda): o FXEXTME parou no Térreo, como nas variantes EST-PB7A–D
  da D-1175. Com a linha 25 cm para fora (como o TSTMODEL1.PY do TQS) processa inteiro (EST-OP-CARGAS-16B).
- Volta conferida: vento (V0, categoria, classe, Ca e cota inicial 6,00) e redutores iguais; o empuxo volta do LDF com a
  parte acidental somada à permanente (59,04 → 5,00 kN/m²), como a leitura do LDF já fazia.
- 1º placar (notebook, EST-OP-CARGAS-16B): 4420 dentro / 1274 fora. Reações 78 % na meta (65 % na apertada),
  esforços 89 % (82 %), aço necessário 69 % (53 %), γz 4/4, esforços verticais dos pilares e do pórtico VTN 100 %.
  Equilíbrio: o caso «Cargas acidentais - Reduzidas» do TQS era comparado com a «Variável» inteira do Estructo
  (4669 × 8296 kN): o comparador agora o liga à «Variável reduzida» (D-2450). PP −0,3 %, permanentes +0,3 %,
  acidentais +0,4 % (fora dos 0,1 %).
- Pendências (fila VI.11d3c): equilíbrio do caso reduzido com o comparador novo; As positivo das V6–V8 dos Tipos
  (TQS 42 × 18 cm² no Tipo 1: vento forte em y nas vigas do pórtico); R mín das vigas do Subsolo e dos Tipos;
  dimensionamento dos pilares (80 dentro / 460 fora); PP −0,3 %.
