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

**Pendências**
- Conferir os atributos no Tekla com `tools/bench/tekla_componentes_daqui.py`; o roteiro já rodou contra o Tekla de mentira.
- Emenda, viga soldada, chapa de nó e perna da solda não vão por atributo.
