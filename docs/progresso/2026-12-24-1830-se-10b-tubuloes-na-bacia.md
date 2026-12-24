## 24/12/2026 — SE.10b: tubulões na bacia de recalques do edifício

- Os tubulões entram na bacia do edifício inteiro, no recalque diferencial e na distorção angular entre pilares vizinhos, com sapatas, blocos sobre estacas e
  radier: na janela da interação, no visualizador de esforços, na Central e no relatório. D-2864.
- No pilar: o recalque da base com o efeito das vizinhas, mais o encurtamento do fuste e o giro do topo. A base recebe o recalque das vizinhas na cota dela.
- O recalque da verificação do tubulão passa a contar estacas, sapatas e radier, com o limite do critério.
- Junta os ramos da SE.10d (#2191) e da SE.6d (#2198), que mexiam nas mesmas telas. O relatório numera as seções conforme as fundações do edifício.
- Testes: `tests/test_bacia_tubuloes_se10b.py`, com a mola e a barra à mão e o efeito das vizinhas refeito pela integração de Boussinesq (recalque total até 0,5 %; só a
  parcela das vizinhas em cotas diferentes, até 3 %).
- Revisor: aprovado; cinco pontos menores, quatro corrigidos e o quinto (sem avisos REC no global com tubulão) já registrado na D-2864.
- Capturas: `docs/capturas/SE.10b-*.png` (`tools/bench/capturar_se10b.py`, sondagem inventada).
- Visual aprovado pelo Eng. Rodrigo em 24/12/2026.
