## 25/12/2026 — MET.33b: raios nas tesouras da cobertura e mesa inclinada do U na ligação

Continua o MET.33 (pedido do Eng. Rodrigo: perfis sempre com a geometria real).

- Tesouras com perfis do catálogo: cada peça é a seção real corrida pelo eixo e aparada nas pontas, em vez da união de chapas de cantos vivos.
  A varredura de volumetria ganhou `em_pe` (caminho no plano vertical), com espelho, escala, IFC e caixa envolvente.
- Montante e diagonal param no fim do raio da alma do banzo (D-3450); as peças continuam sem se atravessar, agora com a geometria real.
- A janela dos objetos paramétricos mostra os cortes do nó com os contornos reais.
- Calculadora de ligação e detalhe em DXF: mesa do U laminado com a inclinação de 1/6 e pontas arredondadas nas mesas do U e nas abas da
  cantoneira (`aco/concordancia.py`, `concordancia_3d.afinar`). A malha da análise não muda.
- Testes: área do corte igual à do contorno (0,1 %) e à publicada (3,5 %), conta à mão da mesa e da aba, casca fechada, e a varredura em pé.
- Montar a treliça de 19 peças passa de cerca de 25 para 65 ms (triângulos de 934 para 3.466).
- Tesoura já inserida num projeto fica como estava; a nova sai com os raios.
- VALIDADO por Eng. Rodrigo em 26/12/2026 (04h26, Cuiabá): ok visual nas capturas das tesouras e da ligação.
