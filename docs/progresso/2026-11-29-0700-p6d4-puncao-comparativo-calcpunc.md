## 29/11/2026 — P.6d4 Caso comparativo da punção com o CalcPunc

Pedido (coordenador, 29/11/2026): próxima fatia da punção depois do #779, o caso comparativo do Estructo com o
CalcPunc. d e ρ pelo negativo e o colapso com a positiva do modelo ficam fora (esperam a laje lisa, L.7c).

O que mudou:
- `tools/puncao/comparativo_calcpunc.py` e `tools/puncao/rodar_calcpunc.py`: rodam o CalcPunc ORIGINAL num processo à
  parte (só leem o repositório do app) em 12 casos: 9 da calculadora isolada digitados também no app (fechado em
  pilar interno, de borda e de canto; pente; stud; L; circular; abertura; colapso com a positiva) e 3 pilares da laje
  lisa do modelo (interno, borda, canto). O que o app devolve (entrada, resultado, memorial em texto, detalhamento e
  o DXF do pilar) fica em `tests/dados/puncao_calcpunc/`, comprimido (256 kB).
- `estructo/puncao/comparativo_calcpunc.py`: a comparação em três camadas (motor × app; documento × desenho do motor
  com as opções do Estructo; detalhe emitido × DXF do app nas regras do escritório), com `juntar_tracos` (o estribo
  tracejado que o Estructo grava em traços), forma dos croquis sem posição e giro e soma das chamadas por posição.
- `tests/test_puncao_comparativo_calcpunc.py`: 82 testes, todos passando. Nenhuma diferença de cálculo; no desenho, só
  as regras do escritório de 22/11/2026 e o título de 4 mm (27/11/2026). Testes que provam que a comparação pega um
  estribo deslocado 0,5 cm, chamada com a quantidade errada, croqui, pilar, abertura ou borda ausentes e cota fora do lugar; o modelo processado hoje ainda monta a entrada gravada (revisão independente: 7 pontos corrigidos).
- `docs/validacao/casos/P6D4-PUNCAO-CALCPUNC.md` (tabela dos 12 casos) e `docs/duvidas/D-494.md` (tolerâncias
  propostas: as da família, D-149).

Pendências:
- AGUARDA VALIDAÇÃO: o Eng. Rodrigo aceitar as tolerâncias e a lista de diferenças da D-494; só então o P.6d4 vira
  `[x]`.
- U, T e girado não têm par no app; d e ρ pelo negativo e o colapso do modelo esperam a L.7c.
