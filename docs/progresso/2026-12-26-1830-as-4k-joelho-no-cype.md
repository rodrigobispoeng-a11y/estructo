# 26/12/2026 18h30 — AS.4k: joelho dos dois lados comparado com o CYPE Connect

- O que mudou: só teste e documentação. O caso de 25 e ±15 kN·m, com as vigas a 10° e enrijecedores inclinados, foi montado e calculado no CYPE Connect v2026.a (nó de teste, não gravado) e
  virou teste em `tests/test_ligacao_casos_cype.py`.
- Resultado: parafusos a menos de 3 %; solda da mesa comprimida até 10 % acima; rigidez 4 % e 11 % acima. Detalhe na D-3697.
- Causa da solda do enrijecedor na alma do pilar abaixo do CYPE (14 % contra 20 %): o caso tinha enrijecedor de cantos vivos. Com o chanfro de 25 mm que o programa sugere,
  a maior dessa solda vai de 4 % abaixo a 16 % acima da maior do CYPE; no caso mais carregado, 53 % contra 49 %. Nenhuma conta mudou; teste novo com dois casos.
- Pendência: com «cantos vivos» escolhido à mão a solda continua abaixo do CYPE, e a calculadora não avisa (D-3697).
