## 26/12/2026 — AS.9l4: cantoneira que trabalha como viga

- Correção contra a segurança: a cantoneira rotulada nas duas pontas que recebia carga de fora dela (outra barra apoiada no vão, telha, vento) saía verificada só à força
  axial, com aproveitamento perto de zero. Agora sai «não verificada», com o motivo, e aparece na Central (D-4125).
- Diagonais, montantes, contraventamentos, correntes e mãos-francesas de cantoneira seguem verificados como antes: conferido nas macros de cobertura e de contraventamento.
- A lista de perfis e a escolha do mais leve deixam de oferecer cantoneira no lugar de viga carregada.

Testes: `tests/test_verificacao_metalica_met21.py`, com a reação e o momento à mão.

Obras já processadas: processe de novo as «Estruturas metálicas» onde houver cantoneira com outra peça, telha ou laje apoiada no vão.

Pendências: a flexão da cantoneira simples não está na NBR 8800; a conta pela AISC 360 fica para quando for pedida.
