# 26/12/2026 18h30 — AS.4k: joelho dos dois lados comparado com o CYPE Connect

- O que mudou: só teste e documentação. O caso de 25 e ±15 kN·m, com as vigas a 10° e enrijecedores inclinados, foi montado e calculado no CYPE Connect v2026.a (nó de teste, não gravado) e
  virou teste em `tests/test_ligacao_casos_cype.py`.
- Resultado: parafusos a menos de 3 %; solda da mesa comprimida até 10 % acima; rigidez 4 % e 11 % acima. Detalhe na D-3697.
- Pendência: a solda do enrijecedor na alma do pilar sai abaixo da do CYPE (14 % contra 20 %). Falta a causa, com um caso em que ela governe.
