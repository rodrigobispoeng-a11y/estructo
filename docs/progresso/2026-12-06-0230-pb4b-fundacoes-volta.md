## 06/12/2026 — PB.4b: fundações e viga alavanca na volta do TQS

Fila da ponte completa e sem perda (T.13). Antes, o «Atualizar o original» ignorava as fundações e listava a viga
alavanca como «Fica».

O que mudou:
- `estructo/tqs/atualizar_original.py`: sapatas e blocos de cada planta pareados (nome e posição, posição, nome) e
  comparados por três vias no sistema local do elemento do Estructo (o bloco do LDF vem com o giro do arranjo do
  catálogo). Sapata: base, excentricidade do topo, altura, rodapé, DFS, colarinho, posição. Bloco: caixa, altura,
  DFS, número, diâmetro e espaçamento das estacas, posição. Viga alavanca: b, h, DFS. Fundações novas e apagadas no TQS
  entram na mesma `Diferenca` (um Ctrl+Z). D-1170.
- Testes: `tests/test_tqs_atualizar_fundacoes_pb4b.py` (oráculos à mão no cabeçalho; volta sem mudança com o bloco
  girado pelo importador; sapata base/altura e excentricidade; bloco caixa/altura/diâmetro/espaçamento e outro número de
  estacas; conflito; alavanca com Ctrl+Z; apagada e nova; sapata que andou com o pilar; bloco pelo LDF do Mod-Padrão).

Pendências: rodada no TQS (EST-PB4B-…); identificar no LDF os números 10, 11 e 15 do FUNDACAO do bloco (embutimento,
comprimento, distância à face?) para que voltem também.
