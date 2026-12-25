## 25/12/2026 — MET.13

- Calculadora «Ligação metálica» (`calculadora.ligacao_metalica`), com a modelagem e a visualização dos resultados no modelo do IDEA StatiCa (ordem do
  Eng. Rodrigo de 25/12/2026); o cálculo segue calibrado pelo CYPE Connect. Telas: `janelas/calculadora_ligacao_metalica.py` e
  `janelas/vista_ligacao.py`. Capturas: `docs/capturas/met-13-*.png`.
- `ligacao_tipos.sugerir`: medidas usuais que cabem nos perfis; não é dimensionamento. Em 30 perfis W e cinco tipos, só a emenda com talas do
  W 150 × 24 fica com a borda abaixo da mínima, e a verificação acusa.
- **Correção no cálculo (MET.11)**: o equilíbrio interno do elemento plástico (a bolha da membrana) usava Newton sem busca e, no patamar, podia
  passar do mínimo e devolver 200 % de deformação plástica num elemento quase sem deformação. A análise então não achava equilíbrio (a emenda
  com talas passava de um minuto sem sair do primeiro passo). Agora há busca pela energia, com teste em 1.200 estados. A busca do passo global também
  ficou exata (falsa posição). Os testes de calibração seguem passando.
- Tempos na nuvem: chapa simples 5 s, chapa de topo 15 s, emenda com talas até 60 s com três cálculos ao mesmo tempo.
- Pendências: MET.13b (DXF), D-3052 (solda da mesa comprimida) e as tolerâncias contra a referência, à espera do aceite do Eng. Rodrigo.
