## 24/12/2026 — SE.5e e SE.5f

Molas e cargas das estacas do radier comparadas com o SISEs do TQS V26.08.042 (EST-RADIER-SOND, sintético).

- Molas: CRH igual em todos os nós; CRV até 0,6 % na estaca isolada e 2,5 % no grupo com o E por faixa de NSPT; até 7,9 % num solo muito mole digitado.
- Decisão do Eng. Rodrigo: manter o efeito de grupo e a carga dos pilares nas molas do radier, que o SISEs não considera (D-2850).
- Cargas nas estacas: as nossas ficam 10 a 28 % abaixo, porque o SISEs usa a inércia bruta do radier, o peso dele nas cabeças das estacas e pilares ligados
  por barras rígidas. Com a inércia bruta e o peso nas cabeças, a nossa malha chega a 1 % nas estacas junto dos pilares e 5 % nas do meio (D-2851).
- `tests/test_radier_sises_se5e.py` e `tools/bench/placar_sises_radier.py` (a grelha à parte com a placa do SISEs dá as cargas a 0,1 %).
- SE.5f: inércia bruta do radier no pórtico quando as molas das estacas vêm da sondagem, critério `portico_radier_estacas_inercia` (D-2851). No
  exemplo de 12 × 7 m com a areia siltosa de `test_radier_estaqueado_se5._com_sondagem` e kv de 2200 tf/m³, as estacas do meio passam de 14,7 para 19,8 tf e as outras sobem 6 a 7 %; a memória de cálculo diz a inércia usada.
