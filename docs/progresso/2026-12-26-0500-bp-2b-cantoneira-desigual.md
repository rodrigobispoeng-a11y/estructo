## 26/12/2026 — BP.2b: cantoneira de abas desiguais na Central

- A cantoneira do escritório ganha a segunda aba. Vazia, as abas são iguais, e o que já estava gravado abre como antes.
- Vale na barra do edifício, com a compressão por uma aba da NBR 8800:2024, 5.3.5.4, na treliça parafusada, na dupla cantoneira, nos elementos
  finitos, no 3D, no IFC e no Tekla (D-3572).
- Propriedades contra a tabela da ArcelorMittal: até 1 %. Testes: `tests/test_cantoneira_desigual_bp2.py`.
- Os testes da treliça que recusavam abas desiguais foram trocados: agora ela aceita.
- O desenho da cantoneira na calculadora e na Central aponta a espessura na aba (antes as chamadas caíam fora da seção).
- Revisão independente: pilar espelhado vindo do Tekla e abas trocadas no nome; agora com aviso e teste de ida e volta.
- VALIDADO pelo Eng. Rodrigo em 26/12/2026: tela da cantoneira (PR 2510).
- Pendências: conferir a orientação no Tekla; BP.2c em `docs/roadmap/56-bp.md`.
