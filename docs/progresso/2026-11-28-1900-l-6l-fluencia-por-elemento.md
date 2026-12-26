## 28/11/2026 — L.6l: fluência por elemento

`els_grelha.com_fluencia(snap, fluencia)`: `fluencia` aceita um dicionário barra ou vínculo → φ, além do φ único; cada
par material × φ vira um material com E/(1 + φ). `vigas.processamento.fluencia_por_barra` dá o φ de cada barra pelo
2Ac/u dela (laje, viga retangular, viga T/L) e `_longo_prazo` usa o critério novo `fluencia_escopo` (padrão: um φ por
pavimento, como antes; D-828). A espessura fictícia do φ único conta também as vigas T.

Testes (3 novos em `test_flechas_grelha_nl.py`): φ por peça à mão (laje 2,25; vigas T 2,2111 e 2,2208); faixa à mão do
longo prazo em 5 % com φ por elemento; φ uniforme no dicionário = φ único; dicionário vazio = curto prazo; vigas pelo
critério com o aviso da faixa de φ. Critérios 256, «Vigas (46)». 543 testes de vigas, lajes, modal, global e critérios
passam.

Pendências: CT-D4f contra o TQS.
