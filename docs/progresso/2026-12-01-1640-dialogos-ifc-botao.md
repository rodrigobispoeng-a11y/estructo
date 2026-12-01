## 01/12/2026 — Diálogos do IFC: «Carregar» e «OK» sem resposta

- Pedido do Eng. Rodrigo: «o botão Importar IFC não habilita o clique». O botão da ribbon funcionava; o que não
  respondia era o «Carregar» da caixa «Carregar IFC da disciplina» (e o «OK» de «Estilo do IFC»): as duas usam a
  `BarraAplicarCancelar` sem campos acompanhados, que nasce com o botão principal desligado e «Nada alterado».
- Correção: `_botao_sempre_ativo` em `estructo_ui/vista3d/painel_ifc.py` liga o botão principal das duas caixas.
- Teste: `tests/test_dialogos_ifc_botao.py` cria as caixas de verdade (os testes da tela trocavam a caixa por uma
  função e não pegavam o defeito). Capturas: `docs/capturas/ifc-carregar-habilitado.png` e
  `docs/capturas/ifc-estilo-ok-habilitado.png`.
- Pendências: nenhuma.
