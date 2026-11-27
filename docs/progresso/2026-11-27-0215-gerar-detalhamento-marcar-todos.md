## 27/11/2026 02h15 UTC — Gerar detalhamento: «Marcar todos» e «Desmarcar todos»

Pedido do Eng. Rodrigo (26/11/2026 22h12 Cuiabá, captura da janela com a área marcada no pé de «O que gerar»):
botões «Marcar todos» e «Desmarcar todos». Ficaram no pé de «O que gerar» e, pelo mesmo motivo, também no pé da lista
de pavimentos (`estructo_ui/janelas/gerar_detalhamento.py`, `_botoes_todos`). Desmarcar todos em «O que gerar» trava o
«Gerar» como antes («Escolha ao menos um item.»).

- Teste: `tests/test_folha_fora_do_projeto_25_11.py::test_gerar_detalhamento_marcar_e_desmarcar_todos`.
- Captura: `docs/capturas/emissao-22-marcar-todos.png`.
- Pendências: nenhuma.
