## 28/11/2026 — L.6m2: geometria das barras guardada no solver

Cartão ao Eng. Rodrigo (mudança no solver): escolhida «Reuse geometry in the solver» (28/11, 20h15 UTC).

- `solver/nucleo._geometria`: comprimento, rotação, cargas nodais equivalentes, T nós → pontas, GL e os índices da
  montagem de cada elemento, guardados pelos bytes exatos do que usam (nós, offsets, v_ref, cargas); o `_Dados` com
  inércia nova (grelha de Branson) só refaz a rigidez local e a condensação. Matrizes guardadas só de leitura.
- `solver/snapshot._eixos_locais`: os eixos locais de `vista.eixos_locais` guardados pelos bytes de (v_ref, pontas).

Tempos (s, antes do L.6m → depois do L.6m2): incremental 10 etapas 11,6 → 8,0; 1 etapa 3,0 → 1,9; taxa mínima
6,1 → 4,2; secante 5,1 → 3,4; fluência 3,0 → 1,8. Igual bit a bit (mesmo script de conferência com uuid semeado):
fatores, deslocamentos, esforços, etapas, curva carga × flecha e flechas das vigas. Testes de análise (114 arquivos) e
de vigas, lajes, pilares, fundações, modal e global passam. Teste novo:
`test_memoria_da_geometria_no_solver_da_o_mesmo_resultado`. Commit separado, para reverter sozinho se preciso.
