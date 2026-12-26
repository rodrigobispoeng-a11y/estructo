## 14/11/2026 — Propriedades da folha no painel Propriedades

Pedido do Eng. Rodrigo (captura anotada da aba da folha): as propriedades da folha no painel da direita e, embaixo,
a marcação vermelha.

- Com a aba da folha à frente e nenhuma vista escolhida, o Propriedades mostra a folha: grupo Folha (formato com as
  medidas, conteúdo, pavimento, pavimento de referência, status), grupo Carimbo (os mesmos valores que o carimbo
  desenha: obra, cliente, local, responsáveis, título, escala, data, concreto, folha n/N, código, revisão) e grupo
  Elementos detalhados (os documentos com vista na folha e a escala de cada um). Só leitura: a lista de emissão edita.
- Embaixo, fixa fora da rolagem, a marcação vermelha «Atualizar detalhamento» com o que mudou e o botão «Atualizar e
  confirmar». A faixa vermelha do topo da aba saiu.
- Com uma vista escolhida, o painel mostra a vista (nome, escala e os atalhos); clicar fora volta à folha.
- Leitura adotada para «pavimento de referência»: o pavimento (ou os pavimentos) de onde vêm os elementos detalhados
  (`DocumentoDesenho.pavimento_id`); detalhes sem pavimento contam como «Edifício». Confirmada por Rodrigo (14/11, 06h23 UTC).
- Código: `estructo/desenho/propriedades_folha.py` (os textos, sem Qt), `PainelPropriedadesFolha` em
  `estructo_ui/folha/vista_folha.py`, `Inspector.mostrar_painel` (painel e rodapé de outra tela, devolvidos sem apagar),
  `JanelaPrincipal.propriedades_da_folha`.
- Testes: `tests/test_propriedades_folha.py`. Captura: `docs/capturas/P7-propriedades-folha.png`.

Pendências: editar formato e carimbo direto no painel, se Rodrigo quiser.
