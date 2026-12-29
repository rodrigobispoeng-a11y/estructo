## 29/12/2026 — CI: testes pesados do MET.14l vão para os lentos

- O que mudou: seis testes de `tests/test_ligacao_emendas_met14l.py` entram em `TESTES_LENTOS` (tests/conftest.py).
  Saem da suíte do PR e do pré-teste e continuam rodando na rodada da main, depois da fila. Nenhum teste, oráculo ou
  tolerância muda.
- Por quê: o pré-teste do #2850 (28/12 23h17 UTC) caiu com «The hosted runner lost communication», sem log. Medido aqui
  (Linux, 4 núcleos, um processo): o arquivo chega a 3,9 GB de pico. Os quatro testes que usam a fixture `encostado`
  (45 s de preparo) e os dois que calculam outro pilar (31 s e 42 s) passam da regra de ~20 s dos lentos (pytest.ini).
  Com 3 ou 4 processos do xdist no mesmo runner, a memória acaba. `test_torcao_do_apoio_met9t.py`, que caiu por memória na
  main em 28/12, usa só 0,5 GB: caiu pelo vizinho.
- O pico vem do MEF não linear (`estructo/mef/nao_linear.py`, LU já na ordem da dissecção). Com uma análise por vez
  (`ligacao_mef.JUNTAS = 1`) cai para 2,7 GB, sem ganho de tempo. Reduzir no cálculo fica para a frente do MEF.
- Medir: `pytest tests/test_ligacao_emendas_met14l.py --durations=12`.
