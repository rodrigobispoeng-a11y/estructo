## 05/12/2026 — PB.2: fundações na ida ao TQS

Fila da ponte completa e sem perda (T.13, `docs/validacao/PONTE-TQS-SEM-PERDA.md`), perdas A1 e A2.

O que mudou:
- `estructo/tqs/ida.py`: cada planta leva `fundacoes`. Sapata: centro do topo (envoltória dos pilares que nascem
  nela), ângulo, base, topo (envoltória + 2 × folga), excentricidade do topo à base, altura, rodapé (h0), DFS, folga.
  Bloco: caixa do contorno, altura, número e diâmetro das estacas, embutimento, espaçamento, distância à face,
  comprimento, DFS. A viga alavanca vai como viga da planta (título VA…). Sapatas, blocos e vigas alavanca saem do aviso
  «fora desta fatia»; sapata corrida, sapata sem pilar e base não retangular ficam fora com aviso próprio.
- `tools/tqs_ponte/montar_no_tqs.py`: op «fundacao» (depois dos pilares) e `Montador._fundacao` pelo `FoundationData`
  dos dados atuais e `CreateFoundation` (exemplos TSTMODEL1/TSTMODEL2), com leitura de volta no registro.
- Dúvidas D-1116 (sapata e ligação do pilar) e D-1117 (bloco), hipóteses a conferir na rodada.
- Testes: `tests/test_tqs_ponte_fundacoes_pb2.py` (7, oráculos à mão no cabeçalho).

Pendências: rodada no TQS (junto com a da PB.1, edifício EST-…); próxima fatia PB.3 (leitura do TQS pela API).

Revisor, 1ª rodada (reprovado) e correções: o pilar sobre sapata ou bloco passa a nascer em «pilar ou fundação»
(NASCEPIFU); espaçamento das estacas pela mesma fila/coluna e aviso para arranjo fora de malha retangular; seção do
«pilar» da fundação = a do pilar quando é um só (circular vai circular); bloco inserido no centro dos pilares com aviso
se não coincide com o centro das estacas; comprimento sempre gravado; avisos dos dados que ficam só no Estructo;
testes de bloco de 3 e de 1 estaca, sapata girada e associada.

Revisor, 2ª rodada (reprovado): a seção do «pilar» da fundação tinha passado a levar o ângulo do pilar e não o do
elemento (o `FoundationData` não tem ângulo; a fundação gira com essa seção). Corrigido: ângulo sempre o do elemento,
circular só com o elemento a 0°, pilar não alinhado pela envoltória com aviso; avisos do contorno do bloco fora do
centro do pilar e do pilar marcado «Viga»/«Laje» sobre fundação; testes do `columnSoilCover` e da raiz absoluta.
