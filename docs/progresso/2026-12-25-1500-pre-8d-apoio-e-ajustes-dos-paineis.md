## 25/12/2026 — PRE.8d: painel alveolar apoiado sobre a viga e ajustes nos encontros

- **Pedido do Eng. Rodrigo (13h17 UTC):** «O painel da laje alveolar deve se apoiar sobre a viga, indo até o eixo ou passando direto pelo apoio» e «Crie ferramentas de ajuste e recorte nos encontros com pilares ou outros elementos».
- **Apoio:** até o eixo da viga (padrão), passando direto ou com entrada fixa, na janela «Laje alveolar» e nas propriedades (D-3084). A planta mostra o painel sobre a viga.
- **Ferramentas em Lajes › Pré-moldados:** «Recortar no elemento» (pilar, viga, muro ou volume, com a folga pedida), «Recortar painel», «Ajustar ponta» e «Retirar ajustes».
- **Defeito corrigido:** a planta não se redesenhava quando só os painéis mudavam.
- **Testes:** `tests/test_apoio_e_ajustes_pre8d.py`. Os da PRE.8a e da PRE.8b ficam com as mesmas contas, agora pedindo a entrada fixa de 10 cm.
- **Revisão independente:** sete pontos corrigidos com teste: canto reentrante da laje em L, ponta além do eixo, cópia e espelho com recorte, arquivo antigo, viga oblíqua junto da do meio, T invertido no meio e critério desconhecido.
- **Concreto armado e protendido:** nenhum padrão de detalhamento mudou.
- **Dependências:** nenhuma nova.
- **Pendências:** ok visual; NBR 14861 (PRE.8c).
