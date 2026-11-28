## 28/11/2026 — U.15n (M.6) Muros e cortinas no memorial

- `fundacoes/muros/memoria_muro.py` (novo): a memória escreve as verificações do motor do MuroCalc, sem calcular:
  - muro (`central.ResultadoMuro`): dados e hipóteses; estabilidade externa por etapa (tombamento, deslizamento, e/B,
    σ na base; NBR 11682 e NBR 6122:2022); fuste, ponta e talão da base (flexão, cortante, fissuração, detalhamento,
    ancoragem fuste→base, emenda do arranque); arranjo adotado. Várias etapas: a etapa vai na coluna da combinação e o
    Intermediário mostra só a pior de cada verificação. Erro do cálculo: NÃO VERIFICADO com a pendência;
  - cortina (`cortinas.dimensionamento.ResultadoCortina`): dados (tipologia, escavação, viga, por trecho ficha,
    estaca, armadura, Md e Vd em tf) e, por trecho, geotecnia, estaca e viga de coroamento; «Não aplicável» só no
    Completo;
  - `texto_pt`: o texto do motor já vem com vírgula decimal; kN, kN·m, kN/m e kPa passam a tf, tf·m, tf/m e tf/m², e o
    lado esquerdo sem unidade de uma comparação («VSd = 43,22 ≤? VRd1 = 110,99 kN/m») vai junto.
- `aplicacoes/memorias.py`: `memorias_de_contencoes` (`processamentos["muros"]` e `["cortinas"]`) e `id_da_contencao`;
  no memorial do edifício, o muro e a cortina calculados substituem a memória do detalhe (todos os trechos).
- `desenho/emitir.memorial_da_selecao`: o detalhe de muro ou de cortina usa a memória do cálculo; cortina sem
  resultado avisa.
- Janela: o processamento global guarda as cortinas calculadas (como já guardava os muros); o memorial usa os muros
  e as cortinas que não mudaram desde o cálculo.
- Testes: `test_memorial_m6_contencoes.py` (6; FS e σ do muro T1 à mão, VSd/VRd1 e Md/MRd em tf, deslocamento da
  cortina que não atende, memorial do edifício e da seleção).
- Capturas: `/mnt/project-files/estructo/memorial/m6/`.
- Ressalva: no tombamento e no deslizamento o motor escreve os momentos e forças sem unidade («111,53/42,00»,
  «ΣEh 37,00», em kN); a razão FS não muda, e os números ficam como o motor escreve.
