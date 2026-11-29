## 28/11/2026 — P.6h6 Cortina com as camadas da sondagem

### O que mudou
- `fundacoes/cortinas/sondagem.py` (novo): porte do `propor`/`_aplicar_cortina` do MuroCalc (item 8.57). Ele monta
  `cortina.solos`/`cortina.perfil` do app a partir do furo, com as correlações do SapataCalc já trazidas para o
  Estructo:
  - γ por Godoy (1972);
  - φ' = √(20·N) + 15° por Teixeira (1996);
  - E = α·K·N, usado na mola de Schmitt.
- `fundacoes/cortinas/dimensionamento.py`:
  - `solo_da_cortina` entra no projeto do app; o NA segue a D-683;
  - os avisos vão para a Central;
  - as hipóteses do resultado citam o furo.
- `modelo/cortinas.py`: campo `sondagem` (id do furo; vazio = o mais próximo da linha), com validação.
- Painel da cortina: a linha «Sondagem (camadas do solo)» mostra o furo em uso. O botão «Escolher a sondagem…»
  aplica a escolha pelo domínio.
- `tools/comparar_cortina_murocalc.py`: caso C9, a cortina com o furo SP-01. No MuroCalc, o laudo é aplicado pela
  importação do app. Os valores saem todos iguais.
- D-683 (decisões do Eng. Rodrigo nos cartões); D-600 com a hipótese 3 resolvida; ROADMAP.

### Testes
`tests/test_cortina_p6h6.py`: correlações à mão, números do MuroCalc (C9), furo mais próximo e escolhido, NA (cortina,
furo seco, furo sem NA), topo abaixo da boca e o painel.

### Pendências
- P.6h7 (integrada ao pórtico e travada pelos subsolos) e P.6h8 (atirantada).
