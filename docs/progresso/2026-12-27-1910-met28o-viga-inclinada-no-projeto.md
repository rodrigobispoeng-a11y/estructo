## 27/12/2026 — MET.28o

Viga inclinada nas «Ligações do projeto» (D-4373) e recorte da viga inclinada de altura variável (D-4372).

- `estructo/aplicacoes/ligacoes_do_portico.py`: `Medida.sobe` traz a inclinação do nó à calculadora, e os eixos de N e Vz giram com a viga. Os nós de inclinações diferentes não recebem o mesmo detalhe.
- «Importar ligações» leva ao 3D o detalhe da viga inclinada; se a inclinação muda no modelo, a ligação fica desatualizada e diz de quanto para quanto.
- A lista mostra a inclinação junto do perfil, e a calculadora aberta por ela só oferece a chapa de topo.
- Corrigido nas macros: o recorte da viga inclinada de altura variável acabava até 58 mm curto, e no «Recorte no encontro» a altura dele se media do lugar errado.
- Corrigido no 3D: a barra de altura variável não mostrava o recorte das mesas, que só saía na fabricação.
- Revisão independente: reprovou na primeira rodada e foram corrigidos o recorte de uma mesa que sumia do 3D acima de 35 % de inclinação, a recusa indevida na esconsa de altura variável, os pares opostos com 0,02 % de
  diferença que não se juntavam e o apoio de altura variável no «Recorte no encontro». Os quatro têm teste.
- Segunda rodada: o recorte mais fundo que meia altura, na altura variável, contava da mesa errada no 3D e na fabricação. Corrigido, com teste. O agrupamento automático passou a juntar os pares com a diferença de até 0,1 %.
- Testes com contas à mão em `tests/test_viga_inclinada_no_projeto_met28o.py`. O teste da MET.28n que esperava a recusa da importação passa a esperar a importação. Capturas: `tools/bench/capturar_met28o.py`.

Pendências: viga inclinada em pilar; achados que já existiam e ficam para outra fatia: a alma da W 530 × 74,0 apoiada em cima da W 610 × 174,0 a −30 % entra 6 mm na mesa; a ponta da viga de pavimento inclinada e
esconsa não segue o ângulo do corte; o «Recorte no encontro» não acha o apoio quando a viga alta lançada a partir dele fica toda acima; comparação com o CYPE Connect e com o Tekla.
