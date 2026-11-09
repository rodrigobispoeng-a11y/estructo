# Latências da vista 3D (I.5)

Medido no notebook do Eng. Rodrigo (NOTE-RODRIGO, Predator Helios 300) em 09/11/2026, commit 14fa370, com
`python -m tools.ensaio_vista3d.latencias` (fora da tela, nenhuma janela aberta).

Máquina: Windows-11-10.0.26300-SP0 · Intel64 Family 6 Model 141 Stepping 1, GenuineIntel · Python 3.13.2
2 vistas 3D abertas (Estrutura 3D e janela 3D do modelador), cada uma fora da tela em 1600 × 900 (FBO na GPU, sem a composição da janela visível), MSAA 8, SSAO. Edifício do ensaio I.2 com 579 prismas. Memória: {'rss_mb': 212.5, 'processos': 1, 'pico_mb': 212.5}.
Placa de vídeo do VTK: NVIDIA GeForce RTX 3070 Laptop GPU/PCIe/SSE2.
Acertos da seleção: {'selecao_acerto': '30/30', 'selecao_raio': '30/30', 'selecao_vazio': '30/30'}.

| Cenário | n | mediana (ms) | p95 (ms) | p99 (ms) | máx. (ms) | limite p95 (ms) | dentro |
|---|---|---|---|---|---|---|---|
| Viga editada no painel Propriedades → 2 vistas 3D | 30 | 34.619 | 39.122 | 43.452 | 43.452 | 100 | sim |
| Ctrl+Z dessa edição → 2 vistas 3D | 30 | 38.882 | 51.467 | 53.855 | 53.855 | 100 | sim |
| Pavimento inteiro movido (comando de domínio) → 2 vistas 3D | 30 | 68.399 | 83.285 | 83.582 | 83.582 | 500 | sim |
| Viga de tipo com 20 repetições (Propriedades) → 2 vistas 3D | 30 | 30.174 | 37.911 | 50.968 | 50.968 | 500 | sim |
| Seleção depois de corte: acerto no pixel | 30 | 4.722 | 6.167 | 7.052 | 7.052 | 100 | sim |
| Seleção depois de corte: 3 px ao lado de uma viga | 30 | 3.15 | 4.9 | 6.165 | 6.165 | 100 | sim |
| Seleção depois de corte: vazio (raio inteiro) | 30 | 14.838 | 19.438 | 20.145 | 20.145 | 100 | sim |

Caminhos: a edição e a replicação passam pelo painel Propriedades (diferença só do elemento editado para as vistas); o pavimento passa pelo comando de domínio (validação do modelo incluída); o desfazer só reverte, sem revalidar. Uma rodada de aquecimento descartada por cenário.

Limites provisórios do PLANEJAMENTO (O2: edição → 3D ≤ 100 ms por elemento e ≤ 500 ms por replicação de pavimento tipo; O3: seleção ≤ 100 ms), julgados pelo p95. O limite do pavimento inteiro movido é hipótese (D-28).

Rodada anterior no mesmo dia (sem a linha da placa): mesmos veredictos, edição 32/35 ms, desfazer 35/39 ms, pavimento
66/73 ms (mediana/p95).
