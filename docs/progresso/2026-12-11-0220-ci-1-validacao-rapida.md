## 11/12/2026 — CI.1: comandos do editor mais rápidos (validação reaproveitada e geometria com triagem)

Pedido do Eng. Rodrigo (11/12/2026): processamento e fluidez «quase instantâneos». Itens I4, I8 e parte do I9 do ranking
medido em `privado/DESEMPENHO/RANKING-DESEMPENHO-2026-12-11.md`. Nada muda de desenho nem de resultado: só tempo.

O que mudou:
- `comandos.Historico.executar` (I4): os erros do «depois» de um comando servem de «antes» do seguinte quando o modelo
  não mudou entre os dois (mesma conferência dos documentos, sem desfazer/refazer, sem `registrar_alteracao` e o mesmo
  `_retrato` do projeto: valores de cada campo até os elementos, comparados por identidade). Validação mais rápida que
  0,1 s não é guardada (conferir o retrato sairia mais caro). Recusa devolve o modelo e mantém o guardado.
- `geometria/poligonos` (I8): triagem pelas caixas (folga 2·TOL) em `segmentos_se_tocam`, `problemas_poligono`,
  `contido_estritamente`, `se_sobrepoem` e nos lados de `ponto_no_poligono`; só pula contas cujo resultado já se sabe.
  `caixa_do_poligono`/`fora_da_caixa` para os furos das cargas lineares (laje com cubetas).
- `protensao_lajes.regiao_do_pavimento`: só as figuras dos pilares (`planta._figuras_pilares`), não a planta inteira.
- `documento._construir` e `arquivo_provisorio._construir` (I9): nomes dos campos guardados por classe.

Medido (nuvem, 4 processadores, sem perfil), OBRA-7: mover pilar/viga 3,1–3,4 s → ~1,0 s; sequência de 33 comandos
(com 14 recusas) 107 → 43 s; obra treliçada 83 → 33 s; abrir 7,0 → 6,0 s.

Conferência de resultado igual: `validar` (com e sem documentos) e `posicao_das_rpus` idênticos entre a main e este ramo
nas 10 obras da nuvem (OBRA-1/2/3, OBRA-7, Mod-Padrao, edifício-modelo e mais quatro obras do material privado); a mesma
sequência de comandos dá as mesmas aceitações e recusas, com as mesmas mensagens, na OBRA-7, na OBRA-1 e numa obra treliçada do material privado.

Testes: `test_poligonos_triagem_caixas.py` (oráculo: as funções antigas copiadas no teste, milhares de casos sorteados
quase degenerados) e `test_historico_reusa_validacao.py`. Rodados: 262 arquivos que tocam validação/geometria, e os 238
que usam o histórico com o reuso forçado em todo comando (limite 0 s): todos passam.

Pendências (próximas fatias): consistência da planta e `onde_cai` dentro da validação; comando só de anotação;
documentos validados uma vez ao abrir e reaproveitados pela tela; a tela pode reusar a validação do histórico em
`atualizar_estado_do_projeto` (thread da interface).
