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
- FS de tombamento e de deslizamento (pedido de 28/11): o motor escreve os momentos e as forças da razão sem unidade
  (em kN); `fs_em_tf` passa esses números a tf e escreve a unidade no parêntese («FS = 11,37/4,28 = 2,66 (mín. 2,00;
  momentos em tf·m/m)»). A razão não muda.
