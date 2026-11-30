## 27/11/2026 — Q.5g2: armadura pelo sólido (B4) ao lado do B3 e do B2 no visualizador (21h30)

**Item:** Q.5g2 do ROADMAP (depois do #635, que trouxe a integração das tensões do sólido).

**O que mudou:**
- `comparacao.armadura_integrada(bloco, solido)`: armadura inferior do B4 pela tração integrada nas seções do sólido
  (`integracao.tirantes`, As = T/fyd, NBR 6118:2023, 17.2.4), com uma nota por faixa (posição da faixa e da seção);
  direção sem seção longe dos pilares e das estacas (h/4, D-651) sai sem valor e com o motivo;
- `comparacao.quadro_armaduras(bloco, carga, solido)`: B3 (treliça, `bielas.calcular` com o rígido de 6 GL), B2
  (CEB-70, um pilar só) e B4, lado a lado; método que não se aplica (treliça que vira mecanismo, B2 com vários pilares)
  sai com o motivo em vez de número;
- janela do bloco flexível: aba «Armaduras B3, B2 e sólido» com o botão «Comparar armaduras (B3, B2 e sólido)».

**Oráculo:** `test_quadro_b3_b2_b4` (B4 = T/fyd com T do cálculo à mão de `test_blocos_integracao_tensoes`, 3 %; B3 e
B2 iguais aos de `armadura_inferior`); `test_aba_armaduras_b3_b2_solido` (tela).

**Captura:** `docs/capturas/q5g2-armaduras-b3-b2-solido.png`.

**Pendências:** B5 (Q.5g3).
