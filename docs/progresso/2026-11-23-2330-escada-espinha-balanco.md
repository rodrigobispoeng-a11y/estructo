## 23/11/2026 — Espinha de peixe e balanço com viga lateral (D-543)

- `escada_viga.py` (armação) e `escada_viga_desenho.py` (planta, cortes A-A e B-B, croquis), pelas regras da rotina
  de escadas estendidas; `escada_lisa._armar_com_apoios` ganhou o deslocamento do topo (`delta`, 0 na lisa).
- Parâmetros novos: bitola e espaçamento do estribo da viga, bitola dos porta-estribos (validados em `escada_aplicacao`).
- Planta do balanço: a viga lateral desenhada e cotada; as cotas da planta saem da face de fora dela.
- Testes: `tests/test_escada_viga_d543.py` (oráculo à mão: estribo, negativa do degrau na espinha e no balanço com ℓb,
  distribuição, viga = lisa com h_v), e os textos livres estendidos aos dois tipos; testes de escada passando.
- Pendência: validação do Eng. Rodrigo (D-543, em especial a viga seguindo pelos patamares).
