## 14/12/2026 — GD.5 a GD.7: «Gerar detalhamento» mais rápido e lajes do Superior/Cobertura de volta

Meta do Eng. Rodrigo (cartão de 14/12/2026 13h10 UTC): «Gerar detalhamento» da OBRA-3 fora do render ≤ 20 s.
Medida na nuvem (4 CPUs, sem perfilador, `tools/emitir_obra` com tempos por etapa), OBRA-3 R02:

| etapa | main | depois |
|---|---|---|
| otimizar textos das lajes | 56 s | 15 s |
| protensão (cabos) | 39 s | 6 s |
| montar as folhas | 20,5 s | 24 s (com 4 folhas a mais) |
| render das perspectivas | 111 s | ~115–126 s (não mexido) |

- GD.5a (`grelha.herdar_resolvidos`): o caso herdado levava o hash da grelha sem o hiperestático e a ELU1 era recusada
  («casos de snapshots diferentes não se superpõem»): 13 lajes do 02-SUPERIOR, 12 da 03-COBERTURA e a V320 sem
  detalhe; a etapa Protensão refazia essas grelhas. Com a correção a emissão volta a 37 folhas (main: 33). Teste
  `test_gd5_herdar_resolvidos.py` (falha na main). Mudança de prancha APROVADA pelo Eng. Rodrigo (14/12, 14h20 UTC).
- GD.5b: o global guarda `resultado_global` também sem a janela de relatórios; «Otimizar textos das lajes» recebe as
  grelhas do último global quando as assinaturas do modelo não mudaram.
- GD.6: com as grelhas, os pavimentos dos textos vão para processos de trabalho (encomendas do PG.27, agora também
  com `pavimentos`). Teste: paralelo = serial (`test_lajes_textos_rapidos_pg34.py`).
- GD.7: `detalhes_tipicos.biblioteca_padrao` (lida uma vez por arquivo/data), `planta_folha.caixa_do_desenho` (sem
  gravar o DXF do corte em cada escala tentada), `folha.memoria` na montagem, preparo das folhas parado. Testes em
  `test_gd7_folhas_sem_repeticao.py`.
- Conferência: DXF e PDF de todas as 37 folhas iguais (normalizados) entre a correção sozinha e a correção com os
  ganhos; só o PDF das perspectivas difere, como já difere entre duas rodadas da main (render não determinístico).
- Pendências: GD.8 (montagem das folhas ~24 s e textos ~15 s até a meta de 20 s), GD.9 (render só do que mudou).
