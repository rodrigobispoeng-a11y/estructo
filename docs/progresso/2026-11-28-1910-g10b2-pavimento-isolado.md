## 28/11/2026 — G.10b2 Perspectiva isolada de pavimento

Segunda fatia da G.10b (thread «Gerar perspectivas e detalhes ampliados»), no mesmo PR da G.10b1 (#726).

O que mudou:
- `perspectivas_folha.pavimento_isolado` e `documento_do_pavimento`: a quina frontal esquerda só do pavimento, com
  «PERSPECTIVA ESQUEMÁTICA - PAVIMENTO X» e «ESCALA 1:N» (escala usual), sem as chamadas das fachadas.
- `documento` aceita título, subtítulo com a escala, altura do título (reduz para caber) e escala usual (`passo`
  None); `arranjo` recebe o passo.
- «Gerar detalhamento» põe a figura na coluna do carimbo, acima da NOTA; a coluna das notas é o lugar dela
  (`folha.conflitos_da_posicao`, `coluna_das_notas`).
- Critério `pavimento_isolado` no estilo das perspectivas (Automático, Nenhum ou o nome) e combo na janela.
- Hipóteses em D-801.

Testes: `tests/test_perspectivas_chamadas.py` (pavimento automático, título e escala usual), `test_perspectivas_folha.py`
(a folha com a figura nova, sem conflito; 5 imagens).

Capturas: `docs/capturas/G.10b2-*.png`.
