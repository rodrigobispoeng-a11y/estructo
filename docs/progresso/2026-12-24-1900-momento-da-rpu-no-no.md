## 24/12/2026 — Auditoria do código: momento da RPU no corte que passa num nó

- `lajes/esforcos_rpu.momento_no_corte`: o corte que passa num nó da malha pega as barras que acabam nele e as que
  começam nele. A média entre os dois lados só valia quando as faixas eram idênticas; onde a largura ou a linha muda no nó
  (junto da viga de borda, de furo ou de capitel), os dois lados se somavam e o momento saía até o dobro naquela estação.
  Agora o corte se parte nas bordas das faixas e vale a média dos dois lados, ou o valor do lado que tem barra.
- Oráculo: momento uniforme de 10 kN·m/m em 4 m dá 40 kN·m em qualquer corte (antes, 60 no nó em que quatro faixas viram três).
- Medido na obra-padrão protendida: a estação a 10 cm da borda dobrava nas oito RPUs (45,5 em vez de 22,8 kN·m na RPU 1).
  Número de cabos e cortante que governa iguais; na RPU 2 aparece um excesso de tensão no ato nessa estação (−14,74 contra
  −14,7 MPa) que o momento dobrado escondia. Nenhuma prancha muda nesse modelo.
