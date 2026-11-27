## 15/11/2026 — «Puxar detalhes» com as folhas de continuação

Pedido vindo do percurso do fluxo completo no app (frente do editor, 15/11/2026): 12 dos 18 detalhes «não couberam» na
folha e o usuário tinha de criar folha por folha; as folhas de continuação automáticas só existiam em `tools/`.

O que mudou:
- `arvore_detalhes.puxar_com_continuacao`: o que não cabe vai para folhas novas com o mesmo conteúdo, formato e
  pavimento («… 2», «… 3»); o detalhe maior que uma folha vazia fica de fora e é avisado. Não muda o edifício: devolve
  as folhas novas e uma diferença única das vistas.
- Aba da folha: «Puxar detalhes…» cria as folhas de continuação (na lista de emissão, pelo desfazer das configurações)
  e executa as vistas no desfazer do modelo; o aviso lista as folhas criadas.
- `tools/prancha_fundacoes._puxar_em_folhas` usa a mesma função.
- Teste: `tests/test_puxar_continuacao.py`.
