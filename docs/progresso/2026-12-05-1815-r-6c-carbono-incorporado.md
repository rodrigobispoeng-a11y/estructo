## 05/12/2026 — R.6c: carbono incorporado no resumo de materiais

Frente «Apresentação dos resultados», fila R.1c (item R.6c, ideia vista no RESDES do TQS).

O que mudou:
- Critérios novos, grupo «Carbono incorporado» (arquivo `emissao`): `carbono_concreto_ate_c32`,
  `carbono_concreto_acima_c32` (kgCO2e/m³), `carbono_aco` e `carbono_cordoalha` (kgCO2e/kg); padrão = HIPÓTESE D-1130
  (ICE v3.0 pela Tabela 2 de Orr et al., The Structural Engineer, jul/2020).
- `estructo/consumo.py`: `FatoresCarbono`, `fatores_carbono_do_projeto`, `carbono` (kgCO2e por pavimento e insumo;
  concreto pelo fck de cada grupo, como `concreto_por_fck`; prumadas de pilar à parte).
- `estructo/resumo_materiais.py`: seção «Carbono incorporado na estrutura» (rosca por insumo, tabela por pavimento em
  tCO2e e kgCO2e/m², notas com os fatores e a hipótese), depois do custo estimado.
- `estructo_ui/janelas/precos_materiais.py`: os quatro fatores no diálogo «Cadastrar os preços dos materiais».

Testes: `tests/test_resumo_materiais.py` (conta à mão: 1552,93 + 178,85 + 998,17 = 2729,95 kgCO2e) e
`test_criterios_por_arquivo.py` (grupo novo na regra dos arquivos).

Capturas: `docs/capturas/R.6c-01-carbono.png`, `R.6c-02-fatores.png` (edifício-modelo).

Pendências: ok visual do Eng. Rodrigo; D-1130 (fatores brasileiros).
