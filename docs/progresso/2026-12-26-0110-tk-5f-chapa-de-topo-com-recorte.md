## 26/12/2026 — TK.5f: chapa de topo em viga com viga, com recorte

- A macro «Chapa de topo» recorta as mesas da viga que chega a outra viga, com altura e comprimento editáveis; antes a ligação era recusada.
- A importação do Tekla mede o recorte e o guarda nos parâmetros da ligação.
- D-3337. Capturas: `tools/bench/capturar_tk5f.py`.

- Rodada no Tekla 2025 em 26/12 (16 min, sem salvar, 359 peças antes e depois): 12 de 14 mudanças certas. As outras duas foram listadas ou desfeitas: a perna no 29,
  que entrou na tabela depois, e as talas das mesas do 77.

Pendente: a resistência da viga recortada.
