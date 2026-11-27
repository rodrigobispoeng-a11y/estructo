# Cobertura normativa

Gerado por `python -m tools.validacao.cobertura_normativa` (item VI.1; plano de validação independente, camada C1 e seção 6).

Lacuna = item citado no código sem ficha na matriz normativa, ou ficha sem teste de fronteira. A citação genérica (norma sem número de item) não entra nas lacunas, mas é contada. Limite conhecido: item citado sem o nome da norma na mesma linha (por exemplo «(17.4.2.2)» ou o campo `item` dos critérios) não é contado; ao criar a ficha, citar a norma junto do item no código.

## Resumo por norma

| Norma | Citações com item | Citações genéricas | Itens distintos | Com ficha | Com ficha e fronteira |
|---|---:|---:|---:|---:|---:|
| NBR 5629 | 6 | 21 | 3 | 0 | 0 |
| NBR 5891 | 0 | 1 | 0 | 0 | 0 |
| NBR 6118 | 879 | 278 | 160 | 15 | 11 |
| NBR 6120 | 0 | 36 | 0 | 0 | 0 |
| NBR 6122 | 76 | 166 | 13 | 0 | 0 |
| NBR 6123 | 3 | 12 | 2 | 0 | 0 |
| NBR 6484 | 0 | 20 | 0 | 0 | 0 |
| NBR 7480 | 0 | 82 | 0 | 0 | 0 |
| NBR 7483 | 0 | 2 | 0 | 0 | 0 |
| NBR 8681 | 32 | 89 | 12 | 0 | 0 |
| NBR 8953 | 0 | 2 | 0 | 0 | 0 |
| NBR 9050 | 5 | 1 | 1 | 0 | 0 |
| NBR 9061 | 0 | 10 | 0 | 0 | 0 |
| NBR 9062 | 0 | 7 | 0 | 0 | 0 |
| NBR 10067 | 0 | 2 | 0 | 0 | 0 |
| NBR 10068 | 0 | 2 | 0 | 0 | 0 |
| NBR 10126 | 0 | 1 | 0 | 0 | 0 |
| NBR 11682 | 7 | 60 | 4 | 0 | 0 |
| NBR 14432 | 0 | 4 | 0 | 0 | 0 |
| NBR 14862 | 0 | 5 | 0 | 0 | 0 |
| NBR 14931 | 0 | 2 | 0 | 0 | 0 |
| NBR 15200 | 0 | 5 | 0 | 0 | 0 |
| NBR 15421 | 0 | 1 | 0 | 0 | 0 |
| **Total** | 1008 | 809 | 195 | 15 | 11 |

## Itens citados no código

| Norma | Item | Edições citadas | Citações | Ficha | Fronteira | Onde (primeiros arquivos) |
|---|---|---|---:|:-:|:-:|---|
| NBR 5629 | 4.5.2.1 | 2018 | 3 | — | — | `estructo/fundacoes/cortinas/motor/cortina/tirantes.py`, `estructo/fundacoes/cortinas/motor/project.py` |
| NBR 5629 | 4.5.3.3 | 2018 | 2 | — | — | `estructo/fundacoes/cortinas/motor/cortina/tirantes.py` |
| NBR 5629 | 5.5.1 | 2018 | 1 | — | — | `estructo/fundacoes/cortinas/motor/cortina/tirantes.py` |
| NBR 6118 | 7.4 | — | 1 | — | — | `estructo/fundacoes/blocos/contrato.py` |
| NBR 6118 | 7.4.7 | 2023 | 2 | — | — | `estructo/aplicacoes/muro_desenho.py`, `estructo/colisao/hospedeiro.py` |
| NBR 6118 | 7.4.7.2 | 2023 | 2 | — | — | `estructo/aplicacoes/muro.py`, `estructo/desenho/insercao_face.py` |
| NBR 6118 | 8.2 | — | 1 | — | — | `estructo/normas/materiais_6118.py` |
| NBR 6118 | 8.2.1 | 2014 | 5 | — | — | `estructo/modelo/__init__.py`, `estructo/modelo/elementos.py` |
| NBR 6118 | 8.2.2 | 2026 | 7 | — | — | `estructo/fundacoes/cortinas/motor/estabilidade.py`, `estructo/fundacoes/cortinas/motor/memoria.py`, `estructo/fundacoes/cortinas/motor/project.py` e mais 2 |
| NBR 6118 | 8.2.5 | 2023, 2026 | 7 | — | — | `estructo/concreto/ancoragem.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` e mais 2 |
| NBR 6118 | 8.2.8 | 2014, 2023, 2026 | 26 | — | — | `estructo/analitico/contrato.py`, `estructo/analitico/solver/snapshot.py`, `estructo/fundacoes/blocos/bielas.py` e mais 9 |
| NBR 6118 | 8.2.9 | 2023, 2026 | 11 | — | — | `estructo/analitico/solver/snapshot.py`, `estructo/fundacoes/blocos/grelha.py`, `estructo/fundacoes/blocos/placa.py` e mais 3 |
| NBR 6118 | 8.2.10.1 | 2023, 2026 | 12 | ✓ | ✓ | `estructo/concreto/secao/materiais.py`, `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py` e mais 3 |
| NBR 6118 | 8.3.2 | 2026 | 3 | — | — | `estructo/fundacoes/cortinas/motor/cortina/tirantes.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | 8.3.5 | 2023, 2026 | 4 | — | — | `estructo/fundacoes/blocos/bielas.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/estacas/fundacalc/armadura.py` e mais 1 |
| NBR 6118 | 8.3.6 | — | 1 | — | — | `estructo/concreto/secao/materiais.py` |
| NBR 6118 | 9.3.1 | 2023, 2026 | 6 | — | — | `estructo/aplicacoes/muro.py`, `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py` e mais 1 |
| NBR 6118 | 9.3.2.1 | 2023, 2026 | 12 | — | — | `estructo/concreto/ancoragem.py`, `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` e mais 1 |
| NBR 6118 | 9.4 | 2023, 2026 | 6 | — | — | `estructo/desenho/barra.py`, `estructo/fundacoes/blocos/central.py`, `estructo/fundacoes/blocos/nos.py` e mais 2 |
| NBR 6118 | 9.4.1.1 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` |
| NBR 6118 | 9.4.2 | 2026 | 7 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/detalhamento.py` |
| NBR 6118 | 9.4.2.1 | 2023 | 1 | — | — | `estructo/colisao/realista.py` |
| NBR 6118 | 9.4.2.3 | 2023, 2026 | 29 | — | — | `estructo/aplicacoes/alavanca.py`, `estructo/aplicacoes/escada_viga.py`, `estructo/aplicacoes/muro.py` e mais 10 |
| NBR 6118 | 9.4.2.4 | 2023, 2026 | 21 | — | — | `estructo/aplicacoes/escada_lisa.py`, `estructo/aplicacoes/muro.py`, `estructo/concreto/ancoragem.py` e mais 7 |
| NBR 6118 | 9.4.2.5 | 2023, 2026 | 15 | — | — | `estructo/aplicacoes/muro.py`, `estructo/concreto/ancoragem.py`, `estructo/fundacoes/blocos/processamento.py` e mais 3 |
| NBR 6118 | 9.4.6 | 2023 | 1 | — | — | `estructo/aplicacoes/sapata.py` |
| NBR 6118 | 9.4.6.1 | 2023, 2026 | 35 | — | — | `estructo/aplicacoes/alavanca_desenho.py`, `estructo/aplicacoes/bloco_desenho.py`, `estructo/aplicacoes/muro.py` e mais 11 |
| NBR 6118 | 9.5.2 | 2026 | 4 | — | — | `estructo/desenho/distribuicao.py`, `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` e mais 1 |
| NBR 6118 | 9.5.2.1 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` |
| NBR 6118 | 9.5.2.2.1 | 2023, 2026 | 9 | — | — | `estructo/aplicacoes/muro.py`, `estructo/aplicacoes/muro_desenho.py`, `estructo/desenho/mover_ponta.py` e mais 3 |
| NBR 6118 | 9.5.2.4.1 | 2026 | 1 | — | — | `estructo/fundacoes/muros/motor/predimensionamento.py` |
| NBR 6118 | 9.6.1.2.1 | 2023 | 1 | — | — | `estructo/protensao/processamento.py` |
| NBR 6118 | 9.6.3.3.2.2 | 2023 | 1 | — | — | `estructo/protensao/tabela.py` |
| NBR 6118 | 11.3.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/project.py`, `estructo/fundacoes/muros/motor/trecho.py` |
| NBR 6118 | 11.3.3.4.1 | 2023, 2026 | 4 | — | — | `estructo/analitico/desaprumo.py`, `estructo/fundacoes/blocos/cargas.py`, `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 6118 | 11.3.3.4.2 | 2023 | 1 | — | — | `estructo/pilares/fluencia.py` |
| NBR 6118 | 11.3.3.4.3 | 2023 | 1 | ✓ | ✓ | `estructo/pilares/esbeltez.py` |
| NBR 6118 | 11.7 | 2026 | 8 | — | — | `estructo/aplicacoes/memorias.py`, `estructo/fundacoes/cortinas/motor/cortina/esforcos.py`, `estructo/fundacoes/cortinas/motor/esforcos.py` e mais 4 |
| NBR 6118 | 11.7.1 | 2023 | 4 | — | — | `estructo/analitico/combinacoes.py`, `estructo/aplicacoes/escada_viga_calculo.py`, `estructo/fundacoes/muros/integrado.py` |
| NBR 6118 | 11.8.2 | 2023 | 1 | — | — | `estructo/fundacoes/muros/integrado.py` |
| NBR 6118 | 11.8.2.4 | 2023 | 3 | — | — | `estructo/analitico/combinacoes.py`, `estructo/fundacoes/blocos/cargas.py` |
| NBR 6118 | 11.8.3 | 2026 | 5 | — | — | `estructo/fundacoes/cortinas/motor/esforcos.py`, `estructo/fundacoes/cortinas/motor/memoria.py`, `estructo/fundacoes/cortinas/motor/memoria_cortina.py` e mais 1 |
| NBR 6118 | 11.8.3.1 | 2023, 2026 | 9 | — | — | `estructo/fundacoes/blocos/fissuracao.py`, `estructo/fundacoes/cortinas/motor/cortina/deslocamento.py`, `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py` e mais 2 |
| NBR 6118 | 12.3 | 2026 | 1 | — | — | `estructo/fundacoes/cortinas/motor/memoria.py` |
| NBR 6118 | 12.3.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | 12.4 | — | 1 | — | — | `estructo/fundacoes/blocos/uma_estaca.py` |
| NBR 6118 | 12.4.1 | 2023 | 4 | — | — | `estructo/fundacoes/blocos/bielas.py`, `estructo/fundacoes/blocos/ceb70.py`, `estructo/fundacoes/sapatas/motor.py` |
| NBR 6118 | 13.2.3 | 2023 | 1 | ✓ | ✓ | `estructo/pilares/dimensoes.py` |
| NBR 6118 | 13.2.4.1 | 2026 | 3 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | 13.2.4.2 | — | 1 | — | — | `estructo/criterios/catalogo/lajes.py` |
| NBR 6118 | 13.2.5 | 2023 | 1 | — | — | `estructo/modelo/elementos.py` |
| NBR 6118 | 13.4.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/esforcos.py`, `estructo/fundacoes/muros/motor/esforcos.py` |
| NBR 6118 | 14.4.1.3 | 2023 | 1 | — | — | `estructo/pilares/tirante.py` |
| NBR 6118 | 14.6.2.2 | 2023, 2026 | 11 | — | — | `estructo/analitico/grelha.py`, `estructo/analitico/portico.py`, `estructo/fundacoes/cortinas/motor/contrafortes.py` e mais 3 |
| NBR 6118 | 14.6.2.4 | 2023 | 2 | — | — | `estructo/vigas/entrada.py` |
| NBR 6118 | 14.6.4.3 | 2026 | 6 | — | — | `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py` e mais 2 |
| NBR 6118 | 14.7 | 2026 | 1 | — | — | `estructo/fundacoes/cortinas/motor/memoria_cortina.py` |
| NBR 6118 | 14.7.2.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/cortina/vedacao.py` |
| NBR 6118 | 14.7.6.1 | 2023 | 1 | — | — | `estructo/analitico/cargas.py` |
| NBR 6118 | 14.7.6.2 | 2023 | 1 | — | — | `estructo/lajes/dimensionamento.py` |
| NBR 6118 | 15.3.1 | 2023 | 2 | — | — | `estructo/concreto/secao/momento_curvatura.py`, `estructo/pilares/analise_secao.py` |
| NBR 6118 | 15.6 | — | 1 | — | — | `estructo/pilares/dimensionamento.py` |
| NBR 6118 | 15.7.3 | 2026 | 10 | — | — | `estructo/analitico/portico.py`, `estructo/criterios/catalogo/muros.py`, `estructo/fundacoes/cortinas/motor/cortina/deslocamento.py` e mais 3 |
| NBR 6118 | 15.8.1 | 2023 | 1 | ✓ | ✓ | `estructo/pilares/esbeltez.py` |
| NBR 6118 | 15.8.2 | 2023 | 1 | ✓ | ✓ | `estructo/pilares/esbeltez.py` |
| NBR 6118 | 15.8.3.1 | 2023 | 1 | ✓ | ✓ | `estructo/pilares/esbeltez.py` |
| NBR 6118 | 15.8.3.2 | 2023 | 3 | ✓ | ✓ | `estructo/pilares/esbeltez.py`, `estructo/pilares/metodo_geral.py`, `estructo/pilares/metodo_geral_obliquo.py` |
| NBR 6118 | 15.8.3.3.2 | 2023 | 2 | ✓ | ✓ | `estructo/pilares/pilar_padrao.py` |
| NBR 6118 | 15.8.3.3.3 | 2023 | 2 | ✓ | — | `estructo/pilares/pilar_padrao.py` |
| NBR 6118 | 15.8.3.3.5 | 2023 | 1 | — | — | `estructo/pilares/obliqua.py` |
| NBR 6118 | 15.8.4 | 2023 | 1 | ✓ | — | `estructo/pilares/fluencia.py` |
| NBR 6118 | 17.2 | 2023, 2026 | 11 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/cortina/tirantes.py`, `estructo/fundacoes/estacas/fundacalc/armadura.py` e mais 3 |
| NBR 6118 | 17.2.2 | 2023, 2026 | 30 | ✓ | — | `estructo/concreto/secao/elu.py`, `estructo/fundacoes/blocos/arranque.py`, `estructo/fundacoes/blocos/ceb70.py` e mais 11 |
| NBR 6118 | 17.2.4.3 | 2023 | 1 | — | — | `estructo/protensao/fretagem.py` |
| NBR 6118 | 17.2.4.3.2 | 2023 | 2 | — | — | `estructo/protensao/diagramas.py` |
| NBR 6118 | 17.2.5 | 2023 | 1 | ✓ | — | `estructo/pilares/obliqua.py` |
| NBR 6118 | 17.3 | 2026 | 1 | — | — | `estructo/fundacoes/cortinas/motor/memoria_cortina.py` |
| NBR 6118 | 17.3.2.1.1 | 2023 | 1 | — | — | `estructo/analitico/els_grelha.py` |
| NBR 6118 | 17.3.3 | 2026 | 1 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py` |
| NBR 6118 | 17.3.3.2 | 2026 | 20 | — | — | `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/vedacao.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py` e mais 3 |
| NBR 6118 | 17.3.3.3 | 2026 | 1 | — | — | `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py` |
| NBR 6118 | 17.3.5.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/memoria_cortina.py` |
| NBR 6118 | 17.3.5.2.1 | 2023, 2026 | 20 | — | — | `estructo/aplicacoes/conferencia_armadura.py`, `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py` e mais 8 |
| NBR 6118 | 17.3.5.2.3 | 2026 | 15 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_alivio.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py` e mais 3 |
| NBR 6118 | 17.3.5.2.4 | 2026 | 3 | — | — | `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | 17.3.5.3 | 2023 | 2 | — | — | `estructo/fundacoes/estacas/fundacalc/armadura.py`, `estructo/pilares/verificacao.py` |
| NBR 6118 | 17.3.5.3.1 | 2026 | 2 | ✓ | ✓ | `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/estacas/fundacalc/armadura.py` |
| NBR 6118 | 17.3.5.3.2 | 2026 | 6 | ✓ | ✓ | `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/cortinas/motor/project.py`, `estructo/fundacoes/estacas/fundacalc/armadura.py` |
| NBR 6118 | 17.4 | 2026 | 4 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/cortina/tirantes.py` |
| NBR 6118 | 17.4.1.1.1 | 2026 | 9 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/cortina/cortante_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py` e mais 1 |
| NBR 6118 | 17.4.1.2.1 | 2026 | 10 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/esforcos.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` e mais 1 |
| NBR 6118 | 17.4.2.2 | 2026 | 28 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/cortina/__init__.py`, `estructo/fundacoes/cortinas/motor/cortina/cortante_circular.py` e mais 8 |
| NBR 6118 | 18.2.4 | — | 1 | — | — | `estructo/criterios/catalogo/pilares.py` |
| NBR 6118 | 18.3 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/memoria_cortina.py` |
| NBR 6118 | 18.3.2.2 | 2023, 2026 | 31 | — | — | `estructo/aplicacoes/alavanca.py`, `estructo/aplicacoes/bloco_desenho.py`, `estructo/aplicacoes/bloco_maior_desenho.py` e mais 10 |
| NBR 6118 | 18.3.2.3.1 | 2026 | 4 | — | — | `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` |
| NBR 6118 | 18.3.3.2 | 2026 | 18 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/cortina/cortante_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/viga_coroamento.py` e mais 1 |
| NBR 6118 | 18.3.6 | — | 1 | — | — | `estructo/vigas/processamento.py` |
| NBR 6118 | 18.4 | — | 1 | — | — | `estructo/fundacoes/estacas/fundacalc/armadura.py` |
| NBR 6118 | 18.4.2 | 2023 | 1 | — | — | `estructo/pilares/verificacao.py` |
| NBR 6118 | 18.4.2.1 | 2026 | 9 | ✓ | ✓ | `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/cortinas/motor/project.py` e mais 1 |
| NBR 6118 | 18.4.2.2 | 2026 | 15 | — | — | `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py`, `estructo/fundacoes/cortinas/motor/memoria_cortina.py`, `estructo/fundacoes/cortinas/motor/project.py` e mais 1 |
| NBR 6118 | 18.4.3 | 2026 | 12 | — | — | `estructo/fundacoes/cortinas/motor/cortina/cortante_circular.py`, `estructo/fundacoes/cortinas/motor/memoria_cortina.py`, `estructo/fundacoes/cortinas/motor/project.py` e mais 1 |
| NBR 6118 | 19.3.3.2 | 2023 | 1 | — | — | `estructo/lajes/dimensionamento.py` |
| NBR 6118 | 19.3.3.3 | 2023 | 1 | — | — | `estructo/lajes/armacao.py` |
| NBR 6118 | 19.4 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/contrafortes.py`, `estructo/fundacoes/cortinas/motor/memoria_cortina.py` |
| NBR 6118 | 19.4.1 | 2023, 2026 | 15 | — | — | `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/cortinas/motor/cortina/vedacao.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py` e mais 6 |
| NBR 6118 | 19.4.2 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 19.5 | 2023, 2026 | 7 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py`, `estructo/fundacoes/sapatas/calculo.py` e mais 4 |
| NBR 6118 | 19.5.2 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 19.5.2.3 | 2026 | 3 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py`, `estructo/fundacoes/sapatas/sapatacalc/structure.py` |
| NBR 6118 | 19.5.2.4 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/structure.py` |
| NBR 6118 | 19.5.3 | 2026 | 1 | — | — | `estructo/puncao/calcpunc/detalhamento.py` |
| NBR 6118 | 19.5.3.1 | 2026 | 4 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py`, `estructo/fundacoes/sapatas/sapatacalc/alavanca.py` e mais 1 |
| NBR 6118 | 19.5.3.2 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 19.5.3.3 | 2026 | 3 | — | — | `estructo/fundacoes/sapatas/sapatacalc/design.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py`, `estructo/puncao/calcpunc/detalhamento.py` |
| NBR 6118 | 19.5.3.4 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/design.py` |
| NBR 6118 | 20.1 | 2023, 2026 | 13 | — | — | `estructo/aplicacoes/escada_lisa.py`, `estructo/fundacoes/cortinas/motor/cortina/vedacao.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py` e mais 6 |
| NBR 6118 | 20.3.2.6 | — | 1 | — | — | `estructo/puncao/calcpunc/calculo.py` |
| NBR 6118 | 20.4 | 2026 | 5 | — | — | `estructo/fundacoes/sapatas/sapatacalc/design.py`, `estructo/puncao/calcpunc/calculo.py`, `estructo/puncao/calcpunc/detalhamento.py` |
| NBR 6118 | 21.2 | 2023 | 2 | — | — | `estructo/fundacoes/blocos/processamento.py`, `estructo/fundacoes/blocos/uma_estaca.py` |
| NBR 6118 | 21.2.1 | 2026 | 4 | — | — | `estructo/fundacoes/blocos/central.py`, `estructo/fundacoes/sapatas/sapatacalc/detalhamento.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py` e mais 1 |
| NBR 6118 | 21.2.3 | 2023 | 1 | — | — | `estructo/protensao/fretagem.py` |
| NBR 6118 | 22.3 | 2023, 2026 | 4 | — | — | `estructo/fundacoes/blocos/processamento.py`, `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` e mais 1 |
| NBR 6118 | 22.3.1 | 2023, 2026 | 13 | — | — | `estructo/criterios/catalogo/fundacoes.py`, `estructo/fundacoes/blocos/bielas.py`, `estructo/fundacoes/blocos/central.py` e mais 7 |
| NBR 6118 | 22.3.2 | 2023, 2026 | 17 | — | — | `estructo/fundacoes/blocos/bielas.py`, `estructo/fundacoes/blocos/central.py`, `estructo/fundacoes/blocos/nos.py` e mais 4 |
| NBR 6118 | 22.4 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` |
| NBR 6118 | 22.4.1 | 2026 | 4 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` |
| NBR 6118 | 22.6 | 2023 | 1 | — | — | `estructo/fundacoes/sapatas/corrida.py` |
| NBR 6118 | 22.6.1 | 2023, 2026 | 3 | — | — | `estructo/fundacoes/sapatas/flexao.py`, `estructo/fundacoes/sapatas/sapatacalc/project.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 22.6.2.2 | 2026 | 5 | — | — | `estructo/fundacoes/sapatas/sapatacalc/alavanca.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py`, `estructo/fundacoes/sapatas/sapatacalc/structure.py` |
| NBR 6118 | 22.6.2.3 | 2026 | 2 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 22.6.3 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/detalhamento.py` |
| NBR 6118 | 22.6.4 | 2026 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/detalhamento.py` |
| NBR 6118 | 22.6.4.1.1 | 2026 | 2 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 22.6.4.1.2 | 2026 | 2 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6118 | 22.7.1 | 2026 | 17 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/memoria.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` |
| NBR 6118 | 22.7.2.1 | 2026 | 10 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` e mais 1 |
| NBR 6118 | 22.7.2.2 | 2026 | 8 | — | — | `estructo/fundacoes/cortinas/motor/bloco_estacas.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/bloco_estacas.py` e mais 1 |
| NBR 6118 | 22.7.3 | 2023 | 1 | — | — | `estructo/fundacoes/blocos/bielas.py` |
| NBR 6118 | 22.7.4 | 2026 | 12 | — | — | `estructo/fundacoes/cortinas/motor/detalhamento.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | 22.7.4.1.1 | 2023 | 7 | — | — | `estructo/aplicacoes/bloco_maior_desenho.py`, `estructo/aplicacoes/muro.py`, `estructo/colisao/colocacao.py` e mais 4 |
| NBR 6118 | 22.7.4.1.2 | 2023 | 2 | — | — | `estructo/criterios/catalogo/fundacoes.py`, `estructo/fundacoes/blocos/complementares.py` |
| NBR 6118 | 22.7.4.1.3 | 2023 | 1 | — | — | `estructo/fundacoes/blocos/complementares.py` |
| NBR 6118 | 22.7.4.1.5 | 2023 | 1 | — | — | `estructo/fundacoes/blocos/complementares.py` |
| NBR 6118 | 24.5.2.1 | 2023, 2026 | 5 | — | — | `estructo/fundacoes/estacas/fundacalc/armadura.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py`, `estructo/fundacoes/sapatas/sapatacalc/structure.py` |
| NBR 6118 | 24.5.2.2 | 2026 | 3 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py`, `estructo/fundacoes/sapatas/sapatacalc/structure.py` |
| NBR 6118 | 24.5.2.3 | — | 5 | — | — | `estructo/fundacoes/estacas/fundacalc/armadura.py` |
| NBR 6118 | tabela 7.1 | 2023, 2026 | 5 | — | — | `estructo/fundacoes/cortinas/motor/project.py`, `estructo/fundacoes/muros/motor/trecho.py`, `estructo/modelo/__init__.py` |
| NBR 6118 | tabela 7.2 | 2023, 2026 | 6 | — | — | `estructo/desenho/comandos_documento.py`, `estructo/fundacoes/cortinas/dimensionamento.py`, `estructo/fundacoes/cortinas/motor/project.py` e mais 3 |
| NBR 6118 | tabela 8.2 | 2023, 2026 | 4 | — | — | `estructo/concreto/ancoragem.py`, `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` e mais 1 |
| NBR 6118 | tabela 8.4 | — | 1 | — | — | `estructo/protensao/vigacalc/protensao_calculo.py` |
| NBR 6118 | tabela 9.1 | 2023, 2026 | 17 | — | — | `estructo/aplicacoes/bloco_maior_desenho.py`, `estructo/aplicacoes/muro.py`, `estructo/aplicacoes/sapata.py` e mais 7 |
| NBR 6118 | tabela 9.2 | 2023, 2026 | 7 | — | — | `estructo/aplicacoes/alavanca_desenho.py`, `estructo/aplicacoes/bloco_duas_estacas_desenho.py`, `estructo/aplicacoes/muro.py` e mais 4 |
| NBR 6118 | tabela 9.3 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` |
| NBR 6118 | tabela 9.4 | 2023, 2026 | 5 | — | — | `estructo/aplicacoes/muro.py`, `estructo/fundacoes/cortinas/motor/ancoragem.py`, `estructo/fundacoes/muros/motor/ancoragem.py` |
| NBR 6118 | tabela 11.1 | 2023, 2026 | 9 | — | — | `estructo/analitico/combinacoes.py`, `estructo/fundacoes/blocos/cargas.py`, `estructo/fundacoes/muros/integrado.py` e mais 2 |
| NBR 6118 | tabela 11.2 | 2023, 2026 | 9 | — | — | `estructo/analitico/combinacoes.py`, `estructo/cargas/psi.py`, `estructo/fundacoes/blocos/cargas.py` e mais 2 |
| NBR 6118 | tabela 13.4 | 2023, 2026 | 3 | — | — | `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py`, `estructo/protensao/processamento.py` |
| NBR 6118 | tabela 17.2 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | tabela 17.3 | 2026 | 2 | — | — | `estructo/fundacoes/cortinas/motor/dimensionamento.py`, `estructo/fundacoes/muros/motor/dimensionamento.py` |
| NBR 6118 | tabela 19.1 | 2023, 2026 | 5 | — | — | `estructo/aplicacoes/sapata.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py`, `estructo/lajes/dimensionamento.py` e mais 1 |
| NBR 6118 | tabela 19.2 | 2023 | 1 | — | — | `estructo/fundacoes/sapatas/puncao.py` |
| NBR 6122 | 3.37 | 2022 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6122 | 5.6 | 2022 | 1 | — | — | `estructo/fundacoes/sapatas/corrida.py` |
| NBR 6122 | 5.7 | 2022 | 7 | — | — | `estructo/fundacoes/sapatas/motor_alavanca.py`, `estructo/fundacoes/sapatas/sapatacalc/alavanca.py` |
| NBR 6122 | 6.2.1.1.1 | 2022 | 3 | — | — | `estructo/fundacoes/sapatas/sapatacalc/admissivel.py`, `estructo/fundacoes/sapatas/sapatacalc/analysis.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6122 | 6.2.1.1.2 | 2022 | 9 | — | — | `estructo/fundacoes/sapatas/sapatacalc/analysis.py`, `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py`, `estructo/fundacoes/sapatas/sapatacalc/rules.py` |
| NBR 6122 | 6.2.2.1 | 2022 | 3 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 6122 | 6.3.2 | 2022 | 7 | — | — | `estructo/fundacoes/sapatas/contato.py`, `estructo/fundacoes/sapatas/sapatacalc/analysis.py`, `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` e mais 1 |
| NBR 6122 | 7.6.2 | 2022 | 14 | — | — | `estructo/fundacoes/sapatas/cargas.py`, `estructo/fundacoes/sapatas/central.py`, `estructo/fundacoes/sapatas/contato.py` e mais 4 |
| NBR 6122 | 8.2.1.2 | 2022 | 7 | — | — | `estructo/fundacoes/estacas/fundacalc/calculo.py`, `estructo/fundacoes/estacas/fundacalc/parametros.py` |
| NBR 6122 | 8.3 | 2022 | 6 | — | — | `estructo/fundacoes/estacas/fundacalc/calculo.py`, `estructo/fundacoes/estacas/fundacalc/parametros.py` |
| NBR 6122 | 8.6.2 | 2022 | 2 | — | — | `estructo/fundacoes/cortinas/motor/cortina/processo.py` |
| NBR 6122 | 8.6.3 | 2022 | 15 | — | — | `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py`, `estructo/fundacoes/cortinas/motor/cortina/processo.py`, `estructo/fundacoes/cortinas/motor/cortina/verificacao.py` e mais 1 |
| NBR 6122 | 8.13 | 2022 | 1 | — | — | `estructo/fundacoes/cortinas/motor/cortina/secao_circular.py` |
| NBR 6123 | 5.3 | — | 1 | — | — | `estructo/modelo/vento.py` |
| NBR 6123 | 6.1.2 | 2023 | 2 | — | — | `estructo/cargas/arrasto.py`, `estructo/modelo/vento.py` |
| NBR 8681 | 4.2.1 | — | 1 | — | — | `estructo/modelo/casos_carga.py` |
| NBR 8681 | 4.2.1.1 | 2025 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.3 | 2003, 2025 | 3 | — | — | `estructo/analitico/combinacoes.py`, `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.3.1 | 2003 | 8 | — | — | `estructo/analitico/combinacoes.py`, `estructo/fundacoes/blocos/cargas.py` |
| NBR 8681 | 5.1.3.3 | 2003 | 4 | — | — | `estructo/analitico/combinacoes.py`, `estructo/criterios/catalogo/gerais.py` |
| NBR 8681 | 5.1.4 | 2003 | 2 | — | — | `estructo/fundacoes/cortinas/motor/estacas.py`, `estructo/fundacoes/muros/motor/estacas.py` |
| NBR 8681 | 5.1.4.2 | 2025 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.4.4 | 2025 | 2 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.5 | 2003, 2025 | 6 | — | — | `estructo/analitico/combinacoes.py`, `estructo/fundacoes/blocos/cargas.py`, `estructo/fundacoes/cortinas/motor/cortina/fissuracao_circular.py` e mais 2 |
| NBR 8681 | 5.1.5.4 | 2025 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.7.2 | 2025 | 2 | — | — | `estructo/fundacoes/sapatas/sapatacalc/coerencia.py`, `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 8681 | 5.1.7.3 | 2025 | 1 | — | — | `estructo/fundacoes/sapatas/sapatacalc/combinacoes.py` |
| NBR 9050 | 6.8.2 | 2020 | 5 | — | — | `estructo/criterios/catalogo/escadas.py` |
| NBR 11682 | 7.3.3 | 2009 | 2 | — | — | `estructo/fundacoes/cortinas/motor/cortina/verificacao.py` |
| NBR 11682 | 7.3.6 | 2009 | 1 | — | — | `estructo/fundacoes/cortinas/motor/memoria.py` |
| NBR 11682 | 7.3.7.2 | 2009 | 1 | — | — | `estructo/fundacoes/cortinas/motor/project.py` |
| NBR 11682 | 8.3 | 2009 | 3 | — | — | `estructo/fundacoes/cortinas/motor/cortina/tirantes.py` |

## Fichas sem teste de fronteira

- NBR 6118, 15.8.3.3.3
- NBR 6118, 15.8.3.3.4
- NBR 6118, 15.8.4
- NBR 6118, 17.2.2
- NBR 6118, 17.2.5

## Fichas de itens que o código não cita

Pode ser item verificado só nos testes ou citação escrita fora do padrão no código; conferir.

- NBR 6118, 15.8.3.3.4
