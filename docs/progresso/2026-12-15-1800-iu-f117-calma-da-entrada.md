## 15/12/2026 — IU.F117 Linhas de fundo param enquanto o engenheiro mexe

Pedido: Eng. Rodrigo (15/12), cortar os tempos do modelador até as metas de desempenho avançadas (comandos ≤ 50 ms).

O que mudou:
- `estructo/prioridade.py`: `entrada_do_usuario()` marca a hora da última entrada; `tela_ocupada()` vale verdadeiro
  por `CALMA_ENTRADA_S` (0,25 s) depois dela, e as linhas de fundo de baixa prioridade esperam no próximo `ceder()`.
  As garantias do M11 continuam (sem espera com a tela parada numa espera do Python; no máximo `ESPERA_MAX_S`).
- `estructo_ui/prioridade_tela.py`: filtro de eventos da aplicação avisa a entrada em clique, duplo clique, soltar,
  movimento, tecla e roda; sai com `desinstalar()`.
- `tools/bench/medir_selecao.py`: espera as linhas de fundo pararem antes de clicar (CPU das outras linhas pelo
  /proc), `ESPERA_MAX=0` e `ESTRUCTO_PREPARO_FOLHAS=1` medem o clique no meio delas.

Medida (nuvem, xvfb, OBRA-7, preparo das folhas rodando, 12 cliques, duas rodadas A/B), 1º quadro P50:
TÉRREO viga 33/62 → 20/20 ms (pior 358/289 → 34/39), viga longa 29/28 → 17/19, pilar 23/24 → 18/15; LAZER viga
24/25 → 19/17 (pior 47/66 → 28/23), viga longa 20/25 → 24/22, pilar 18/20 → 18.

Diagnóstico: os picos da seleção (260–420 ms em 1 de cada 4 cliques) eram o preparo das folhas (EM.9) e o recorte 3D
disputando o interpretador. Baixar o `sys.setswitchinterval` não resolveu; a lista guardada dos cadeados também não
(sem as linhas de fundo, o `cadeado_em` já é barato) e foi largada.

Testes: tests/test_calma_da_entrada_iu_f117.py (5) e os do M11/IU.F89/EM.9.

Pendências: medir no notebook; o preparo das folhas fica mais lento enquanto o engenheiro mexe sem parar (anda nas
pausas de 0,25 s).
