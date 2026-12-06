## 05/12/2026 — PB.1: critérios e cargas sem perda na ida ao TQS

Pedido do Eng. Rodrigo (05/12/2026): ponte Estructo ↔ TQS completa nos dois sentidos, «sem perda de dados e
informações». Levantamento do que já existe e do que se perde em cada sentido em
`docs/validacao/PONTE-TQS-SEM-PERDA.md` (medição da ida no edifício-modelo completo: 26 avisos, 15 elementos fora;
API do TQS V26 lida para saber o que fecha cada perda). Fila nova T.13 (PB.1 a PB.8) no ROADMAP.

O que mudou (PB.1):
- `estructo/tqs/ida.py`: o pacote leva a CAA de projeto, os cobrimentos nominais por elemento (do usuário ou da
  tabela 7.2), os ψ de cada caso do usuário; a carga da cobertura (retângulo) e a do reservatório (peso da água num
  polígono de 24 lados com a mesma resultante) vão como cargas por área numa região e saem do «fora desta fatia».
- `tools/tqs_ponte/montar_no_tqs.py`: operação «materiais» (fck de vigas/lajes, pilares com variações por piso,
  fundações, CAA, cobrimentos; lidos de volta no log) e «caso» (caso adicional do TQS com o γf do PERM/ACID do modelo
  padrão e os ψ do Estructo). As cargas dos casos do usuário deixam de ser somadas no caso 1 e vão no caso de grelha
  próprio; a carga concentrada leva FX, FY, MX e MY; a carga por área numa região é lançada
  (`CreateAreaDistributedLoad`); os casos de grelha são zerados entre elementos (os dados atuais do TQS persistem).
- Teste antigo ajustado pela mudança de requisito, sem mudar valor à mão: em `test_tqs_montar.py` o 0,5 tf/m² do caso
  «Paredes» saía somado no caso 1 (2,5); agora fica no caso 2 (caso 1 = 2,0). Os testes de plano ganharam o campo
  das cargas adicionais (vazio nos edifícios sem caso do usuário).

Testes: `tests/test_tqs_ponte_sem_perda_pb1.py` (8, oráculos à mão: tabela 7.2, pisos, peso da água) e os da ponte
(`test_tqs_montar`, `test_tqs_ida`, `test_edificio_*_tqs`, `test_tqs_conferir_ida`, `test_d798_*`): 85 passam.

Revisor, 1ª rodada: reprovado por a carga da cobertura e a do reservatório poderem sumir no TQS sem aviso quando
caem fora de laje (no TQS a carga por área só vai à laje). Corrigido: aviso com a fração fora de laje (D-1115); aviso
de arredondamento também na carga por área (D-1110); aviso de caso de carga com nome repetido ou igual a G/Q;
levantamento sem o «balanço» que esta fatia não fez.

Dúvidas: D-1110 (carga por área com 3 casas, aberta), D-1111 (caso de grelha dos casos do usuário), D-1112 (CAA e
cobrimentos), D-1113 (sinal de FX/FY/MX/MY), D-1114 (piso das variações do fck), D-1115 (carga por área fora de laje). Próxima: D-1116.

Pendências: rodada no TQS (edifício EST-…) para confirmar D-1110 a D-1114; a volta ainda lê só os casos 3 e 4 do LDF
(os casos adicionais voltam no PB.3), então «Conferir a montagem» acusa as cargas dos casos do usuário até lá.
