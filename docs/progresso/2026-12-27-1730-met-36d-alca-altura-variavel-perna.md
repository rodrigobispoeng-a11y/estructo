## 27/12/2026 — MET.36d: a alça que prende, enrijecedor na altura variável e perna de uma solda só

- Alça da posição do enrijecedor: na mão, prende nos mesmos lugares do clique (mesas e alma das peças que chegam, meio da peça). As marcas aparecem como losangos no eixo, e o
  rótulo diz em que prendeu. Nos repetidos, prende o que está na mão (D-3846).
- O enrijecedor avulso entra na peça de altura variável, com a altura de mesa a mesa que ela tem ali (D-3845). O cursor, as cotas e as alças valem também nela, e a mesa da viga
  inclinada se acha na face do pilar que se inclina. A chapa de nó continua a recusar essa peça (D-3696).
- Perna de uma solda só: a caixa «☐ Só esta», ao lado de «Perna − 6 +», muda a solda clicada e deixa as outras do mesmo parâmetro (D-3843 resolvida). O painel mostra o campo
  «Pernas próprias» só quando há alguma. Vai com a cópia e com as escravas, e não fica nos últimos valores usados nem nos padrões do usuário.
- A alça da posição corre no eixo da peça: na altura variável o meio da chapa sai dele, e a alça perdia o rótulo no arraste.
- A perna própria não vai ao componente nativo do Tekla, que tem uma perna só; o envio avisa pelo caminho de sempre.
- Corrigido: a viga de altura variável que chega de esquadro tinha a marca da mesa medida no eixo do pilar, e não na face; a 5 %, até 14 mm fora. Vinha da MET.36c.
- Corrigido: apertar e soltar a alça sem andar, na primeira vez, dava erro.
- Achar as marcas ao pegar a alça: 3 a 4 ms no pórtico de teste.

Testes: `tests/test_ligar_met36d.py`, com as contas à mão. O teste da AS.4b que pedia a recusa do enrijecedor avulso passou a pedir a da chapa de nó. Capturas e GIF:
`tools/bench/capturar_met36d.py`.

VALIDADO por Eng. Rodrigo em 27/12/2026 (13h51, Cuiabá): ok visual das três ferramentas no 3D.
