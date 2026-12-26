## 26/12/2026 — Junção do nó de treliça (MET.29h a 29k) com as chapas de nó (MET.22b a 22b5)

Ramo `claude/juncao-no-de-trelica-e-chapas-de-no`: a pilha #2490, #2505 e #2514 com a #2504, #2534 e #2543. Só resolve os conflitos das duas; não traz função nova.

- **Uma conta só para o corte da barra:** `_Montador._pedacos` e `_cortado` (`aco/fabricacao.py`) cortam a barra solta, a viga inclinada e a barra
  da treliça, pela ligação do modelo ou pela típica. `Trelica.cortadas` traz todas as barras.
- **Pranchas da treliça:** ficam as da MET.22b (coluna «CORTE», pontas, quadro das chapas). O quadro «COMPRIMENTO (mm)» da MET.28c sai: sem ligação no
  modelo, a barra já é cortada na face do banzo, e nenhuma sobra de eixo a eixo por falta de corte. Os testes da MET.28c que olhavam isso acompanham.
- **Barra com a chapa da macro numa ponta e a típica na outra:** as duas pontas andam juntas, para o mesmo lado, e a barra não entorta. Sem isso, a
  regra da MET.29h tomava o corte típico por outra ligação e deixava a ponta no eixo.
- **Barra de faces iguais nas típicas:** continua na frente da chapa, como nas capturas do #2490. A regra nova do lado (MET.29h) vale nas ligações do modelo.
- **Perfis duplos:** o contraventamento em dupla cantoneira, dois U ou caixão não ganha a chapa típica e sai num aviso só.
- **Conferência:** nas folhas do galpão exemplo, das tesouras em K e em X e do galpão com tubos, os textos e as medidas são os da pilha da MET.22b,
  fora a área de pintura e a espessura 6,3 (antes 6,4) do enrijecedor, que vêm da geometria real dos perfis (MET.33, já aprovada).
- **Pendente:** chapa típica dos perfis duplos.
