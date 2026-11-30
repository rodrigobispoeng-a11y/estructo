## 28/11/2026 — U.15i (M.4): memória das sapatas e dos blocos passo a passo

### O que mudou

- `estructo/fundacoes/sapatas/memoria_sapata.py` (sem Qt) escreve a memória da sapata pela `SapataProcessada`, sem
  recalcular. As seções são:
  - dados;
  - solo (área comprimida e pressão de borda × σadm, NBR 6122:2022, 7.6.2), com a combinação que governa e, no
    Completo, a tabela de todas;
  - flexão de cada malha na combinação que a governa (Md, As,calc, As,mín, arranjo);
  - as verificações estruturais do motor do SapataCalc (punção, bielas, pressão de contato, ancoragem, arranque), uma
    linha por resultado diferente, com as combinações. O texto do motor sai em tf e com vírgula decimal.
- `estructo/fundacoes/blocos/memoria_bloco.py` escreve a memória do bloco pelo `BlocoProcessado`. As seções são:
  - dados;
  - carga em cada estaca nas características × Radm e o efeito de grupo; no Intermediário, só a estaca mais
    carregada;
  - menor ângulo de biela e maior tirante por direção × faixa adotada (22.3.1, 22.6.3);
  - nós (22.3.2) e ancoragem do tirante (9.4.2.5);
  - pressão de contato (21.2.1);
  - fissuração dos tirantes (17.3.3.2);
  - os erros da Central que esses passos não cobrem;
  - a armadura adotada (Completo).
- O memorial do edifício, o do pavimento e o da seleção usam a memória do processamento no lugar da memória do
  detalhe (que só trazia a armadura). A janela passa `processamentos_sapatas` e `processamentos_blocos`.
- Testes: `tests/test_memorial_m4_fundacoes.py`, 6 testes com oráculos à mão (σmáx e σadm em tf/m², As,mín 10,80 cm²,
  R,k da estaca, As,nec do tirante, ℓb,disp 52 cm). O bloco com Radm de 50 kN aponta o passo 2.

### Pendências

- U.15j: arranque da sapata com o Ø dos pilares (hoje NÃO VERIFICADO, porque o motor não recebe o Ø); viga alavanca,
  corrida e bloco flexível pelo modelo sólido.
- Ok visual do Rodrigo (RV-720).
