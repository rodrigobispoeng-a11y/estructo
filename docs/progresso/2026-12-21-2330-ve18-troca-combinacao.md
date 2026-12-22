## 21/12/2026 — VE.18: troca de combinação do visualizador de esforços, o resto

- Item: VE.18 (`docs/roadmap/40-ve.md`), a fila da frente VE depois do VE.16 (o VE.14 já estava na main).
- Medida (OBRA-7, pickle `privado/DESEMPENHO/VE/o7-portico-04-06-main-e8ad710.pk`, CPU sem perfil, P50 de 20 trocas):
  06-LAZER 74 → 54 ms, 04-TÉRREO 40 → 26 ms. Roteiro novo `tools/bench/medir_troca_combinacao.py` (LP=1 perfil por
  linha).
- O que mudou (`estructo_ui/janelas/visualizador_esforcos.py`, `estructo/analitico/visualizador_esforcos.py`):
  cores das estações uma vez (antes, topo e eixo: o dobro de `cores_tqs`), moldes float32 do eixo e das hachuras
  guardados com a estrutura das barras, contas no lugar, ceil no lugar do searchsorted, rótulos em bloco
  (`_fmt_lista`), seleção pelo índice da cena (`_DiagramasEmVetor.na_ordem`; antes ~9 ms percorrendo as barras).
- Conferência: `tools/bench/igual_diagramas.py` (agora com os rótulos) dá os 360 casos iguais à main; testes com
  oráculo em `tests/test_ve18_troca_combinacao.py` (montagem manual pelos `PontoDiagrama` e `cor_tqs`, `_fmt` valor a
  valor, ceil × bisect nas âncoras) e os do VE.1–VE.16 verdes.
- Sem mudança de desenho nem de tela.
- Pendências: o que sobra da troca na 06-LAZER (~54 ms): cores das 280 mil hachuras (~14 ms), montagem dos pontos
  das hachuras (~8 ms), rótulos (~3 ms), legenda e VTK.
