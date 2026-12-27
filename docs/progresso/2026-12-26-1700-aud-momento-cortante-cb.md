## 26/12/2026 — AUD: momento com cortante dos dobrados pela seção efetiva e teto do Cb

Achados da revisão linha a linha das contas de `aco/` contra a NBR 8800 e a NBR 14762. Os dois davam resistência a mais.

- **Momento com cortante (NBR 14762, 9.8.4) no edifício:** usava o momento da seção inteira. A norma pede o de início de escoamento da seção efetiva (9.8.2.1), que a calculadora
  «Perfil metálico» e a terça contínua já usavam. Nos 404 dobrados do catálogo, com fy = 345 MPa, a efetiva dá até 37 % menos (U 100 × 60 × 2,00); em 118 deles, mais de 3 % menos. O
  resultado agora mostra M0,Rd e as duas parcelas.
- **Cb até 3 (NBR 8800, 5.4.2.3):** a calculadora e a terça contínua não tinham o teto; o edifício tinha. Só muda a carga concentrada junto de um engaste (D-4141).

**Recalcular:** edifício com viga, terça ou barra de perfil dobrado perto do limite; barra da calculadora com carga concentrada junto de um engaste.

**Testes:** `tests/test_momento_com_cortante_dobrados.py`, com o Wef de 9.8.2.1-b e o Cb à mão. Nenhum teste antigo mudou.
