## 24/12/2026 — VI.11e3p1: teste da tira do pilar que derrubava os lotes

- **Causa:** nenhum teste vazava critério. O `test_onde_ha_cubetas_metade_para_cada_vizinha` dependia, sem declarar, do critério antigo das
  nervuras que a fixture de módulo `lisa` deixava ligado. No CI o `worksteal` às vezes manda só ele para outro processo, sem a `lisa`; ali vale o
  padrão atual (D-2641) e o cálculo chama `cortantes_das_barras(..., momento=True)`, que o falso do teste não aceitava.
- **O que mudou:** os dois testes do arquivo que montam a laje pedem a fixture do critério, e o falso repassa os argumentos. Nenhum valor mudou.
- **Conferido:** falha repetida rodando o teste sozinho; agora passa sozinho e com o arquivo inteiro. Nos sete arquivos em que só parte dos testes
  usa fixture de módulo com o padrão antigo, os outros 117 passam sem ela.
