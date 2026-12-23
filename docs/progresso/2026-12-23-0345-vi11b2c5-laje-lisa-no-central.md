## 23/12/2026 — VI.11b2c5

- D-2593: no Modelo VI, a laje no pilar sem viga liga a um nó próprio no centro e vai ao pilar por uma ligação só, com a rigidez do
  pilar, como o superelemento do TQS. Antes cada face ia por elo rígido direto ao pilar. Critério
  `portico_vi_laje_lisa_no_central` (padrão 1).
- Placar da curta no modelo VI contra o TQS: 47 linhas fora da meta → 2, as duas no P7 (0,12 × 0,37 e 0,10 × 0,38 kN·m). Aço
  necessário 166/166 e reações 64/64 na meta.
- Versão de 19 tipos: 9 fora da meta (eram 16 no último placar). É modelo IV, que esta mudança não toca: a melhora vem do que
  entrou na main depois. Aço necessário 412/412.
- Testes: os 7 novos, os 37 arquivos que montam o Modelo VI, critérios e registros passaram; não rodei a suíte completa.
- Pendências (VI.11b2c6): hiperestático em P5 e P6 na grelha, pontas da V3 e da V4 e P10 nos lances 19 e 20 da versão alta.
- Revisão independente: aprovada; corrigidos o nó novo tomado como nó do pilar na transferência de cargas e o aviso da hipótese.
- Limite: só uma geometria medida no TQS (40 × 65 com o lado maior em y); pilar girado, circular ou poligonal segue com o elo rígido.
