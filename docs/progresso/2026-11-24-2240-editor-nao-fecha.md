## 24/11/2026 — Editor de armaduras não fecha ao editar a armadura

Pedido do Eng. Rodrigo (24/11/2026 22h26 Cuiabá, thread «APRIMORAMENTO EDITOR DE ARMADURAS»): «a janela do editor está
fechando ao fazer alterações nas armaduras»; «apagar um ferro fecha o editor e abre uma caixa de diálogo pedindo se quer
refazer o detalhe».

Causa: todo pedido do editor que muda o elemento do modelo (apagar, inserir, esticar, juntar ou trocar bitola de barra
da viga calculada, faixa e edição de estribos, armadura lateral, grampo, alojamento, copiar lance, corte, furo,
protensão, tipo de estribo, liberar armadura do TQS) fechava a janela (`accept`); a janela principal aplicava o pedido,
chamava `refazer_detalhe_pelo_calculo`, que pergunta «Refazer ... pelo cálculo de agora?», e só então reabria o editor.
Recusada a pergunta, o editor ficava fechado.

O que mudou:
- `EdicaoDocumento.pedir_ao_modelo`: o pedido vai a `aplicar_no_modelo` (dado pela janela principal) no laço de eventos,
  sem fechar; sem quem aplique (editor solto), fecha como antes.
- `TelaInicial.aplicar_no_editor`: grava a edição à mão (como a troca de planta), aplica o pedido
  (`_aplicar_pedidos_do_editor`, a mesma cadeia de antes) e põe o detalhe refeito na mesma janela, com o mesmo zoom
  (`trocar_documento`). A edição é do próprio engenheiro: `refazer_detalhe_pelo_calculo` não pergunta nesse caminho.
  O «Refazer pelo cálculo» do menu do detalhe continua perguntando.
- Teste `tests/test_editor_nao_fecha_25_11.py` (falha sem a correção): Delete de barra da viga duas vezes na mesma
  janela, grampo no pilar, editor solto.

Pendências: o «1x36» do grampo do pilar acompanhar a faixa (rodada anterior).
