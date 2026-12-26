## 25/12/2026 — TK.5d: a ligação mudada aqui muda o componente no Tekla

**O que mudou**
- «Enviar ao Tekla» leva a mudança da ligação ao componente dela, em vez de mandar chapas e parafusos ao lado dos dele.
- Depois de mudar, o envio confere o componente. Se ele não ficou como a ligação daqui, volta ao que era, e a lista diz qual mudança não foi.
- O que não tem atributo conhecido aparece na lista com o valor de antes e o de agora, para mudar no Tekla.
- «Atualizar pelo Tekla» oferece apagar aqui a ligação inteira cujo componente foi apagado lá. Antes só listava as chapas.

**Oráculo** (`tests/test_tekla_componentes_tk5d.py`): um Tekla de mentira que refaz a ligação a partir dos atributos com regra escrita à parte, e os atributos da chapa de
topo calculados à mão.

**Revisão**: reprovou a primeira versão com sete achados. Os principais: chumbadores e solda soltos quando o pilar foi apagado junto ou o componente ficou sem peças,
mudança de até 3 mm perdida sem aviso e aceita na conferência, topo da viga inclinada na chapa simples e aviso falso com parâmetros automáticos. Seis corrigidos com teste
e os roteiros da revisão repetidos; o do componente explodido ficou na D-3335. Não houve segunda rodada.

**Conferido no Tekla 2025** (25/12, commit 9e3b572de, `tools/bench/tekla_componentes_daqui.py`): chapa de topo (144), chapa simples (146), placa de base (1042) e enrijecedores
(1003). As 12 mudanças feitas no Estructo chegaram certas ao componente, sem peça dobrada, e a comparação seguinte não achou diferença. Nos cinco componentes, com a emenda (77), o
apagado lá foi oferecido aqui como a ligação inteira. O modelo ficou com as mesmas peças e não foi salvo. A espessura das talas da alma da emenda entrou depois, pela sonda
dessa rodada (`tpl1`), e só tem o teste simulado.

**Pendências**
- Talas das mesas, viga soldada, chapa de nó e perna da solda não vão por atributo.
- Viga inclinada com componente ainda não foi vista no Tekla.
