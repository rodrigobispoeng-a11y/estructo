## 27/11/2026 — P.6h2 e P.6h3: cortina de estacas do modelo até a emissão

Thread «Fluxo cortina de estacas», pedido do Eng. Rodrigo de 27/11/2026: «levar o fluxo de dimensionamento de cortinas,
detalhamento e emissão, da mesma forma que foi feito para os muros de arrimo». Escopo escolhido por ele: balanço,
espaçada e justaposta (fora: secante, tirantes, integração ao pórtico, etapas).

O que mudou:
- P.6h2a: o pacote de cálculo do MuroCalc 1.2.0 copiado sem mudança de cálculo em `estructo/fundacoes/cortinas/motor/`
  (só os imports), com os testes de oráculo do app em `tests/cortina_motor/` (1.159 testes).
- P.6h2: `fundacoes/cortinas/dimensionamento.py` leva a cortina do modelo ao projeto do app (cotas absolutas, NA, lado
  do solo, materiais, cobrimento) e chama a armadura automática, a análise e o detalhamento do app; critérios
  `cortinas_*` na Central (categoria Muros); janela de cálculo (`estructo_ui/janelas/calculo_cortina.py`) pelo botão
  «Calcular muro» com a cortina selecionada. Oráculo: Murthy (2003), Example 20.1, p. 892–894.
- P.6h3: `aplicacoes/cortina_desenho.py`, três documentos por trecho, todos da aplicação «cortina» (pasta Contenções):
  corte típico (1:50, níveis absolutos), estacas pelo detalhe do FundaCalc (arrasamento no fundo da viga) e viga de
  coroamento pelo detalhador de vigas (pedido do Eng. Rodrigo de 27/11/2026 03h37 UTC, em vez do desenho do MuroCalc).
  Detalhador «cortinas» no «Detalhar elementos» e no global (grupo fundações).
- `folha.caixa_ocupada`: a caixa da vista na folha passa a contar o comprimento dos textos horizontais (o título e as
  notas do detalhe do FundaCalc passavam da caixa e a vista seguinte caía em cima).
- D-600 (hipóteses da fatia, aberta).

Testes: `tests/test_cortina_p6h2.py`, `tests/test_cortina_p6h3.py` (Detalhar, global, editor, verificar, folha e
emissão DXF/PDF), `tests/cortina_motor/`, os testes de critérios e de folha afetados.

Pendências: secante, camadas da sondagem, integração ao pórtico, memória de cálculo da cortina no memorial, avisos
COR na Central de avisos, D-600 (a) e (b).
