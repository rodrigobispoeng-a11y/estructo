## 20/11/2026 — Fatia da sapata: ramo próprio e perna do ferro da malha (D-423)

Thread «Fluxo completo sapatas». A fatia da sapata isolada (commit e34ce6d da thread de pilares) veio para o ramo
`claude/project-thread-7nzey5` por cherry-pick, com o diário `2026-11-19-2330-fatia-sapata.md`.

- Perna do ferro da malha: pesquisadas as 26 sapatas das pranchas 004 e 006. A regra h_borda − 2c do motor é a do
  escritório; o «22 numa sapata de 45» é a 2ª camada de uma chanfrada com h0 = 30 (D-423).
- `aplicacoes/sapata.perna_segunda_camada`: a 2ª camada da malha inferior (e as faixas) com 2ø a menos, para cima ao
  cm, como as pranchas (antes um ø para baixo, que dava 23 em vez de 22 com ø10). O caso da fatia não muda (54/52).

Testes: `tests/test_sapata_perna_escritorio.py` (5; falham sem a mudança), mais os testes de sapata e colisão.

## Pendências
- D-423, aberta: qual malha vai por baixo (escritório: em geral a paralela a y, a de maior momento; motor: sempre x).
- Validação visual do Eng. Rodrigo da fatia (capturas de 19/11, sem mudança no caso).
