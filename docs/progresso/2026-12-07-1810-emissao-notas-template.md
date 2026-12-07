## 07/12/2026 — Emissão: notas padrão de fôrmas e carimbo do template do escritório

Pedidos do Eng. Rodrigo (07/12/2026 13h40–13h46 Cuiabá), PR #1087.

- `estructo/desenho/template_escritorio.py`: o template particular (`biblioteca-padrao/template-escritorio.dxf`, fora
  do git, ou a variável ESTRUCTO_TEMPLATE_ESCRITORIO) com o carimbo (logotipo, dados do escritório, rótulos,
  revisões), a simbologia e as notas de fôrmas; campos variáveis do projeto (D-1301).
- Carimbo do escritório: com o template, os quadros e rótulos vêm dele e o código escreve só os valores; altura 188,3 mm.
- Folha de fôrmas: simbologia acima do carimbo, tabela de consumo na faixa escura dela e notas acima da tabela.
- PDF: as hachuras do template nas cores dele; Arial → Liberation Sans onde não há Arial.
- Testes: `tests/test_template_escritorio_07_12.py` (template sintético); os outros rodam sem template (conftest).
- Decisão do Eng. Rodrigo (cartão, 07/12/2026): a tarja «não liberado» (com o logotipo) saiu do repositório e vai para a
  pasta particular `biblioteca-padrao/` (ESTRUCTO_TARJA_NAO_LIBERADO); sem ela, a folha sai sem tarja.
