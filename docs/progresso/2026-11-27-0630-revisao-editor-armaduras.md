## 27/11/2026 — revisão do editor de armaduras: falhas achadas e corrigidas (06h30)

Pedido do Eng. Rodrigo (27/11/2026 00h58 Cuiabá): «faça uma revisão geral do editor de armadura e identifique possíveis
falhas»; 01h35: «pode aplicar todas as correções»; depois: «verifique a otimização do editor, de forma que não ocorram
travamentos nem delays». Decisões dele nos cartões: posição repetida editada «vira posição nova»; edição à mão
depois de refazer pelo cálculo «ser reaplicada».

## O que mudou (testes em `tests/test_revisao_editor_27_11.py`, cada um falha sem a correção)

1. Edição à mão reaplicada no detalhe refeito pelo cálculo (`aplicacoes/reaplicar_edicao.py`): casamento a três
   (base do cálculo, editado, novo) pela forma e pelo lugar, com as posições renumeradas e o deslocamento do conjunto;
   o que não casa vira aviso na linha de mensagem do editor.
2. Barra editada de posição repetida vira a próxima N livre, com a chamada e o conjunto (`_posicao_nova_se_repetida`).
3. Refazer pelo cálculo da viga: só a grelha do pavimento dela, sem as flechas (352 s → 6 s no edifício-exemplo, mesmo
   desenho do Detalhar completo), numa linha própria com janela de andamento (`estructo_ui/janelas/em_segundo_plano.py`).
   A coleta de lixo fica parada durante o cálculo (ela derrubava o programa ao rodar na outra linha).
4–6. Níveis travados no detalhe refeito; Ctrl+Z do editor desfaz a ação no modelo; recusa do modelo no editor.
7–9. Ponta no vértice vizinho, faixa com menos de 2 estribos e valor digitado no grip: recusas em português.
10. Estribos da viga com `uso="estribo"` (o aviso falso de pino no croqui sumiu).
Achado no caminho: o desenhado no nível «Desenho do usuário» não gravava («nível 255 não existe»); corrigido.

## Tempos do editor (detalhes reais do edifício-exemplo)

Passar o mouse, soltar e desfazer: 1 a 33 ms em todos os tipos. Prévia do grip da viga: até 259 ms numa barra com cota
de ponta; o custo é o n² de `pecas_do_ferro.acompanhar_cota`, que o PR #623 corrige (não mexido aqui para não
conflitar). O primeiro arrasto pagava a carga do detalhe da viga (~70 ms): os módulos agora carregam ao abrir.

Capturas: `docs/capturas/rev-27-11-posicao-nova.png`, `docs/capturas/rev-27-11-edicao-reaplicada.png`.

Pendências: conferir junto com o #623 depois que ele entrar (mesmo arquivo `comandos_documento.py`); suíte completa
só depois do ok.
