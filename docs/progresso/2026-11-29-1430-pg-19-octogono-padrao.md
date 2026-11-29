## 29/11/2026 — PG.19: octógono circunscrito vira o padrão da envoltória mínima

Decisão do Eng. Rodrigo (cartão, 29/11/2026 14h00 UTC): «Sim, octógono como padrão». Base: medição da ponte no
notebook, edifício de teste só vertical com 1 processo: 828 s com a elipse de 24 pontos e 405 s com o octógono, com
os 120 lances iguais (arranjo, bitola, estribo; As total 764,78 cm² nos dois). Antes do #793, 1196 s; TQS, 199 s.

O que mudou:
- `pilares_envoltoria_minima_pontos`: padrão «Octógono circunscrito (8 pontos)»; `OpcoesPilar.envoltoria_octogono`
  padrão True;
- D-982 corrigida: a garantia «elipse inteira dentro» supõe a curva Mx-My convexa, e a curva do ELU não é exatamente
  convexa (D-697, até 1,6 % perto da tração pura); a folga entre vértices fica limitada a esse desvio, como a dos 24
  pontos sobre a elipse (até 0,9 %);
- `tests/test_fatia_pilar.py`: o oráculo à mão (Md,tot da envoltória sobre a elipse) roda com a opção da elipse,
  posta no projeto do teste; o oráculo não mudou. `test_pilar_envoltoria_octogono_pg19` confere o novo padrão.

Testes: 2981 de pilares, critérios, global, fundações, relatórios e memorial; as 2 falhas do novo padrão eram estes
dois testes, corrigidos como acima.

Muda resultado onde a envoltória mínima governa (momentos verificados até 8,2 % maiores, a favor da segurança).
