## 06/12/2026 — Importar do TQS cria uma obra nova

Pedido do Eng. Rodrigo (05/12/2026 20h25 Cuiabá): «um edifício que foi importado do TQS entra como uma nova obra e
não dentro de uma obra aberta».

O que mudou:
- `estructo_ui/comandos_modelador.py` (`importar_tqs`): o edifício lido da pasta do TQS vai para um projeto novo
  (obra com o nome do edifício, perfil de unidades das preferências, critérios do edifício como no Novo projeto). A obra
  aberta não muda; com alterações não salvas, a pergunta Salvar/Descartar/Cancelar vem antes (Cancelar mantém a
  aberta). Funciona também sem obra aberta. A volta de um edifício que saiu da obra pelo «Enviar ao TQS» continua sendo
  o «Atualizar o original» (PB.4), na obra aberta.
- Dica do botão atualizada.
- Testes: `tests/test_importar_tqs_interface.py` (obra nova, aberta intacta, cancelar no salvar, sem obra aberta).

Pendências: nenhuma.
