## 27/12/2026 — MET.28n

Chapas da alma recortada com a viga inclinada (D-4371).

- Calculadora de ligação metálica: campo «Inclinação da viga» na chapa de topo em viga de apoio. O recorte, a chapa, os furos e as chapas de reforço se sugerem com ela, e a análise usa a viga inclinada de verdade.
  Contas em `estructo/aco/ligacao_viga_inclinada.py`.
- Macro do 3D: as chapas de reforço acompanham a viga inclinada, com a mesma conta da calculadora.
- Corrigido na macro e no «Recorte no encontro»: o recorte da viga inclinada acabava curto e a mesa dela batia na da viga de apoio.
- O 3D da viga de pavimento inclinada acaba o recorte no esquadro dela, como a fabricação.
- `tests/test_tekla_ligacoes.py`: cada canto redondo se confere com o fim do próprio recorte; antes os dois acabavam no mesmo ponto do eixo.
- Detalhe em DXF: cotas das chapas no esquadro da viga e corte rente à chapa de topo.
- Testes com contas à mão em `tests/test_alma_reforcada_viga_inclinada_met28n.py`. Capturas: `tools/bench/capturar_met28n.py`.

Pendências: recorte da viga inclinada de altura variável; viga inclinada nas «Ligações do projeto» e em pilar; comparação com o CYPE Connect e com o Tekla.
- Revisão independente: a mesa da viga de pavimento inclinada entrava 5,6 mm na do apoio no 3D, sem aviso; e a inclinação de uma das duas vigas se perdia ao trocar o tipo na tela. Corrigidos, com teste.
