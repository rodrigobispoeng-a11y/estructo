## 23/12/2026 — P.12e1a: calculadora de consolo com almofada de elastômero simples e esquema em 3D

- **O que mudou:** botão «Consolo» em Ferramentas › Concreto armado › Ligações. A janela dimensiona o consolo curto ou muito curto
  (tirante, costura, estribos, biela) e verifica a almofada simples no mesmo cálculo, com o esquema em 3D cotado, o corte com as
  armaduras, o detalhe em DXF e o memorial em PDF.
- **Cálculo:** `estructo/concreto/consolo.py` (NBR 9062:2017, 7.2.1 e 7.3); a/d maior que 1 é recusado e mandado à calculadora de viga.
- **Testes:** `tests/test_consolo_p12e1.py` (casos da referência, CBPE 2025 e TCC da UFPE) e `tests/test_calculadora_consolo_p12e1.py`
  (botão, unidades, cotas do 3D, detalhe).
- **Capturas:** `docs/capturas/P.12e1-*.png`.
- **Dúvida:** D-2252.
- **Pendências:** P.12e1b, almofada fretada, espera casos de comparação; P.12e1c, consolo no modelador. A janela não dimensiona a
  armadura de suspensão da carga indireta nem a almofada que gira nas duas direções.
