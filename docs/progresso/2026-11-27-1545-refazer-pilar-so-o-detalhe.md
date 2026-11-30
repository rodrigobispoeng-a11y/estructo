## 27/11/2026 — refazer pelo cálculo do pilar desenha só o pilar do detalhe (15h45)

**Item:** fila da frente do editor de armaduras, item 2 (HANDOFF, «Revisão do editor de armaduras»): medir o «Refazer
pelo cálculo» de pilares, sapatas e blocos no edifício-exemplo e restringir ao elemento o que passar de 1 s.

**Medido no exemplo (nuvem):** pilar 1,5 s, fundação (bloco) 0,9 s, escada 0,0 s, laje 7,5 s. O do pilar desenhava os
12 pilares (112 prumadas) para refazer um.

**O que mudou:**
- `pilares_do_modelo.documentos(..., so_do_detalhe=)`: só o pilar ou o grupo do detalhe pedido é desenhado; os
  igualados ao primeiro (tarja «IGUALADO») contam pelo próprio nome.
- `detalhar.gerar(..., detalhe=)` e `Contexto.detalhe`; `refazer_pelo_calculo` passa o nome do detalhe.
- Pilar: 1,5 s → 0,2 s no exemplo, com o mesmo desenho.

**Teste:** `test_refazer_o_pilar_detalha_so_ele` (P1 e P2 de `test_fatia_pilar`, P2 igualado ao P1): uma chamada de
`pilar_detalhe.documentos` com o nome do detalhe e a mesma assinatura do Detalhar elementos completo. Falha sem a
mudança (duas chamadas).

**Pendências:** a laje (7,5 s) é a grelha de um pavimento, já restrita; roda fora da linha da interface com a janela de
andamento. Bloco abaixo de 1 s: fica.
