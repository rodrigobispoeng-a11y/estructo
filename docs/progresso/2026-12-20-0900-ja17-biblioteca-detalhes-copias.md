## 20/12/2026 — JA.17: abrir a biblioteca de detalhes sem reler a cada vez

Notebook (20/12, ja16): a janela Blocos de detalhes levava 2,6 s (P50); a biblioteca aberta
(`%APPDATA%\...\recuperacao\detalhes-tipicos.estructo-detalhes.json`, 22 MB, 73 detalhes, ~136 mil primitivas,
disco local) leva 2,5–3,2 s só no `dt.abrir` (leitura estrita: `de_dict` e `validar_detalhe` primitiva por
primitiva). A janela em si, 0,2 s. Na nuvem a biblioteca é vazia (83 ms).

- `dt.abrir`: a leitura do mesmo conteúdo (tamanho e SHA-256 dos bytes) fica guardada em memória como pickle; cada
  chamada devolve objetos novos (a janela edita a biblioteca no lugar: renomear categoria muda os detalhes). A 1ª
  leitura da sessão usa a memória em disco do GD.10b quando existe (o Gerar detalhamento a grava), sem gravá-la na
  abertura (comprimir custa ~2× a leitura).
- `_abrir_para_leitura` e `abrir` dividem a leitura (`_lida_do_conteudo`).
- `tools/bench/medir_abrir_biblioteca.py`: biblioteca sintética do tamanho da do notebook e conferência de igualdade.

Sintética 38 MB (nuvem): 1ª 1,7 s (antes 1,2–1,6), seguintes 0,25–0,31 s (antes igual à 1ª), sessão nova com a memória
em disco 0,62 s. Testes: 3 novos + os 738 dos detalhes típicos.
