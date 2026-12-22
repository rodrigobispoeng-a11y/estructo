## 22/12/2026 — VE.26: troca de combinação repartida entre os núcleos do processador

**Item:** VE.26 (docs/roadmap/40-ve.md), thread «Medir o visualizador de esforços no notebook (2)».

**Diagnóstico.** `tools/bench/linhas_troca_visualizador.py` (tempo por linha) na 06-LAZER da OBRA-7, na nuvem e no
notebook (i7-11800H, com outras validações ocupando ~40 % da CPU). No notebook, dos 84 ms da troca com o relógio: cores
25, rótulos 11, hachuras 6, extremos das barras 7, pontos do diagrama 8, procura da barra escolhida 5.

**O que mudou.** Cores e hachuras repartidas entre linhas no núcleo Rust; `pontos_diagrama` e `extremos_barras` novas no
núcleo; `_fmt_lista` num formato só; `cores_tqs` sem conta à toa; `barras_do_elemento` sem percorrer as barras quando o
elemento não está na cena.

**Prova.** `tests/test_ve26_troca_paralela.py`; 360 casos iguais (`igual_diagramas.py`) e 105 quadros iguais pixel a
pixel (`igual_quadro_visualizador.py`), contra a main com as contas em numpy. Revisor: aprovado; as ressalvas sobre
linha negada pelo sistema e teste de ponta a ponta foram atendidas.

**Medida (nuvem, 4 núcleos, P50 de 25).** Troca na 06-LAZER: 29,9 → 15,7 ms (18,0 ms noutra rodada).

**Pendências.** Medir antes × depois no notebook. O 1º quadro (índices das linhas, rótulos do VTK) não mudou.
