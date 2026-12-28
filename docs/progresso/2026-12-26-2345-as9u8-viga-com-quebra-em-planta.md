## 26/12/2026 — AS.9u8: viga de aço com quebra em planta

- A força horizontal na borda dos vãos passa a ser verificada na viga com quebra em planta: torção, flexão e flecha de lado (D-4046). Antes ela saía sem verificação.
- Toda viga de aço com quebra passa a ser verificada com a torção das próprias cargas. Perfis abertos que atendiam podem deixar de atender.

Testes: `tests/test_viga_com_quebra_na_borda_as9u8.py`.

Pendências: a ligação das pontas não é verificada com essa torção.
