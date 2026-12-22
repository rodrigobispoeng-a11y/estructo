## 12/12/2026 — VI.10b5b: apoio da viga fixo entre rodadas (D-2190)

**Achado:** três rodadas do mesmo global da OBRA-3 R02 deram a V313 da 03-COBERTURA com «Apoio P108» (T, bf 97 cm,
As,mín 2,82 cm²) numa e «Apoio P801» (retangular, bf 14 cm, As,mín 1,06 cm²) noutra. Os dois pilares ocupam o mesmo
trecho do eixo; as seções de flexão saíam de um conjunto de apoios ordenado só pela face de entrada, e o empate ficava
com a ordem do hash (PYTHONHASHSEED). O apoio que não ficava com os vãos vinha retangular.

**O que mudou:**
- `vigas/entrada.py`: `chave_do_apoio` (face de entrada, face de saída, pilar antes de viga, nome em ordem natural) em
  `apoios_no_eixo`; `unir_coincidentes` junta os apoios com as mesmas faces num só, com aviso (D-2190).
- `vigas/dimensionamento.py`: `secoes_flexao` sem conjunto, na ordem de `chave_do_apoio`.
- Varredura do passo das vigas (planta.apoios_da_viga, figuras, leitura, armação, fissuração, pilares nascendo): o
  resto itera listas na ordem do modelo ou ordena por chave completa; nenhum outro conjunto decide resultado.

**Testes:** `tests/test_vigas_apoio_coincidente_d2190.py` (4, inclusive o dimensionamento em processos com
PYTHONHASHSEED 0 a 4; falha no código antigo). Testes de vigas, determinismo e fissuração (383) e os que usam a entrada
da viga (724) passam.

**Pendências:** confirmar numa rodada da OBRA-3 R02 que a V313 sai igual nas três rodadas (fica com a frente de
desempenho); D-2190 é hipótese, sem caso do TQS com dois pilares no mesmo lugar.
