## 17/12/2026 — FA.3: furo em viga não pede a grelha de novo

Pedido do Eng. Rodrigo (17/12/2026 8h40 Cuiabá): «ao inserir um furo na viga, a grelha está sendo recalculada, mesmo após
um processamento global ... por que recalcular a grelha para inserir um simples furo em viga?».

Causa: `Pavimento.furos_viga` entrava na assinatura da planta usada pelas grelhas e pelo pórtico guardados do global
(`processamento.assinaturas_da_analise`); o furo mudava a chave e a grelha era resolvida de novo, e o pavimento ficava
bloqueado por «global obrigatório». Nem a grelha nem o pórtico leem o furo: só a verificação da viga (13.2.5.1,
`vigas.entrada`), que roda no processamento do pavimento.

O que mudou: `furos_viga` entra em `processamento.FORA_DA_ANALISE`, como os cabos em planta (RR.12). As assinaturas
completas continuam vendo o furo (folhas, revisões).

Registro de global gravado antes desta mudança (assinatura completa, com o furo): `plantas_alteradas` aceita também a
assinatura completa de agora, e a obra antiga não pede o global de novo.

Testes: `tests/test_furo_viga_fora_da_analise_fa3.py` (oráculo: a grelha resolvida com e sem o furo tem o mesmo texto).
