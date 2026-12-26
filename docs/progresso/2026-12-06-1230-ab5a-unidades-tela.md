## 06/12/2026 — AB.5a texto da tela na unidade do campo

Achado da varredura AB (thread «APARÊNCIA E BOTÕES»): rótulos do catálogo de critérios citavam kN («em kN/m»,
«kN·m/rad») com o campo em tf, e os avisos do núcleo saíam em kN na calculadora de viga («Md = 400,00 kN·m maior que
MRd») com a tela em tf·m.

- `textos_tela.rotulo_na_unidade(rotulo, grandeza)`: troca a unidade interna pela de apresentação no rótulo
  (Central de critérios: cartões, tabela, ⓘ e sobrescritas).
- `textos_tela.nas_unidades_da_tela(texto)`: número seguido de kN, kN·m, kN/m, kN/m², kN/m³ ou kPa convertido para a
  unidade da tela, com as casas de apresentação; aplicado aos avisos das calculadoras (viga, protendida, escada,
  estaca) e das janelas de resultados (pilares, sapatas, blocos, cortina). O domínio continua em kN.
- Teste `tests/test_unidades_tela_ab5.py` (oráculo: 1 tf = 9,80665 kN).
