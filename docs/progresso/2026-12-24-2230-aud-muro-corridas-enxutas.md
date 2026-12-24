## 24/12/2026 — AUD: corridas do bloco do muro no aço necessário

- Decisão do Eng. Rodrigo: enxugar as corridas da base do muro sobre estacas. Antes, o Ø da base no espaçamento da distribuição;
  agora a corrida de menor aço que atende o As,nec e, no bloco flexível, o VRd1 (`motor.bloco_estacas.corridas_enxutas`),
  com as Ø do escritório a partir de Ø8, passo em cm inteiro de 10 a 20 cm. A verificação e a memória usam a mesma corrida.
- Muro de exemplo (base 40 cm): Ø12,5 c/10 → Ø10 c/11. Em 32 muros a corrida caiu de 0 a 60 %, sem mudar o estado das
  verificações. Em 96 muros, as barras desenhadas em cada metade da base dão de 1,00 vez o As,nec para cima.
- As corridas ficam por igual de quina a quina (a barra da quina saía a 1,5 cm da vizinha).
- Fora do adaptador do Estructo, a regra do MuroCalc não muda (testes do motor intactos).
