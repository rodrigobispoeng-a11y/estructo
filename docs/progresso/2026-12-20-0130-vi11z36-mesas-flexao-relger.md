## 20/12/2026 — VI.11z36: mesas da flexão das vigas iguais ao BCs do RELGER (D-2363, D-2323 fechada)

- **O que mudou:** `analitico/portico.py` (`abas`, `secao_da_barra`) guarda a mesa da flexão sem o limite de meio vazio
  da nervurada (D-1965 fica só na rigidez), critério `portico_mesa_flexao_sem_meio_vazio` (padrão 1);
  `vigas/processamento.mesas_da_viga` usa essa mesa. `vigas/dimensionamento.zona_negativa_extremo` ganha
  `h_a_efetivo`: o L do «a» da mesa do apoio extremo a partir do eixo efetivo desse apoio, critério
  `vigas_mesa_extremo_a_eixo_efetivo` (padrão sim). `tools/bench/mesa_extremo_relger.py` mostra a nova regra.
- **Medida (obra-padrão, pickle do `diag_vigas_obra.py`):** pontas extremas iguais ao RELGER 66 → 72 de 72; mesas dos
  vãos 91 → 95 de 98; aço das vigas dentro 379/379 com 5–10 % 3 → 1; reações 266/268 e esforços 587/588 iguais.
- **Testes:** `tests/test_mesa_flexao_extremo_d2363.py` (3), mais os das mesas, critérios, vigas, grelha e pórtico.
- **Pendência:** D-2363 vai para a lista «Rever pela norma» (14.6.2.2 limita b1 a 0,5·b2 também na flexão).
