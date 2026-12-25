## 25/12/2026 — TK.2b: peças apagadas e movidas no Tekla

**O que mudou**
- O projeto guarda o GUID das peças do edifício no Tekla (`Edificio.ponte_tekla`, fora das assinaturas do cálculo).
- «Atualizar pelo Tekla» mostra o que foi apagado lá com uma caixa desmarcada; só o marcado sai daqui (D-3214).
- O elemento feito no Tekla é reconhecido depois de movido para qualquer lugar. A cópia feita no Tekla entra como elemento novo.
- «Enviar ao Tekla» não recria o que foi apagado lá e não desfaz a seção mudada numa peça feita no Tekla.

**Oráculo** (`tests/test_tekla_vinculo.py`): peças movidas, apagadas e copiadas à mão na leitura.

**Pendências**
- Conferir no Tekla do notebook que a marca do envio fica gravada na malha.
