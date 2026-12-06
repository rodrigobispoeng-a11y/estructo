## 06/12/2026 — PB.5c: volta do pilar inclinado

Rodada PB.5b (EST-PB5-INC): o P8 vai de 1000 a 1010 cm pelo centro, com «INCLINADO» no LDF de cada planta. A
importação tomava o eixo do primeiro lance (1001,25), e o bloco B1 «andava» 1,25 cm na volta.
- `importar_ldf`: pilar com «INCLINADO» (retangular ou circular) entra com x; y no centro da planta do nascimento,
  inclinado e topo_dx/dy até o centro da última planta; lances derivados (`pilar_inclinado.atualizar`); aviso se uma
  seção sai da reta. Poligonal inclinado: aviso, fica no eixo do primeiro lance.
- `atualizar_original`: pilar inclinado com base e topo iguais nos três lados segue a comparação normal da seção;
  inclinação mudada no TQS dá a linha «Fica» (não anda sozinho).
Testes: `tests/test_tqs_atualizar_pb5.py` (3 novos no lugar do teste do «Fica» antigo).
