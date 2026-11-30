## 28/11/2026 — Visualizador: tensões na base das sapatas

Pedido do Eng. Rodrigo (thread «TQS vs ESTRUCTO», 13h50): «Quero ver agora os diagramas de tensão na base de sapatas».

O que mudou:
- `estructo/fundacoes/sapatas/tensoes_base.py` (novo): a pressão de cada sapata por combinação, do mesmo cálculo das
  sapatas (`cargas.verificar_sapata`, contato rígido unilateral do SapataCalc), bruta no solo quando a Df existe;
  envoltória das características ponto a ponto; máximo, área comprimida, comparação com a σadm; malha para a vista.
  Sapatas de viga alavanca e corridas ficam nos avisos.
- Visualizador, grupo «Fundação» (pórtico do edifício): «Tensões no solo» (ícone `tensoes_solo`), «Diagrama em pé» e a
  lista das combinações (envoltória das características primeiro). Cor e isolinhas pela escala escolhida, legenda na
  unidade de pressão do projeto, nome e σ máx (e σadm) em cada sapata, vermelho quando passa; tabela por sapata.
- Captura `docs/capturas/tensoes-solo-sapatas.png`.

Testes: `tests/test_tensoes_base_sapatas.py` (oráculo da flexão composta: 100 kPa centrado; 160/40 com e = B/10;
envoltória; σadm; planta girada; edifício-exemplo; botão no pórtico).

Pendências: recalques, bacia de recalques e distorção angular entre pilares (próxima fatia).
