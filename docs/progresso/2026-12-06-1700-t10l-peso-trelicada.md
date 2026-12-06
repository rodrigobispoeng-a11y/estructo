## 06/12/2026 — T.10l peso próprio da treliçada importada

- Achado da VI.10 (5ª rodada): OBRA-1 com PP +51 % (ΣFZ 2101,86 × 1389,21 kN do TQS); só nas permanentes, a variável
  bate (−1,1 %).
- Causa medida no notebook (só leitura do LDF do TQS e somatório do Estructo, mesmo total de 2101,86 kN): no LDF do
  TQS V26 a 1ª coordenada negativa vem colada no comando («VNERV-4833.941555, -249.569982 ANG 0 ESX100.0000 …»). O
  leitor separava o comando por espaço: os 616 VNERV das duas plantas com treliçada caíam como «comando não lido», as
  14 treliçadas ficavam sem blocos e o somatório usava o peso de maciça (hipótese conservadora D-57). Conta à mão:
  maciças de 16/20 cm contra o PP do TQS (0,157/0,176 tf/m²) dão ~702 kN, contra 712,65 kN medidos.
- Correção (`estructo/tqs/ldf.py`): VNERV, CAPITEL e BURACO reconhecidos com a coordenada colada; `_palavra` aceita a
  chave colada no número («ESX100.0000»; antes lia 0 e só acertava por coincidência quando o bloco tinha 100 cm).
- Teste com oráculo à mão `tests/test_tqs_trelicada_t10l.py` (3): leitura colada; somatório da treliçada desconta
  (γc − γEPS)·V de cada bloco (−3,097970 kN para 2 blocos de 100 × 40 × 12 e 1 de 60 × 40 × 12); CAPITEL e BURACO.
- Guilherme-Anna (VNERV com coordenadas positivas): somatório igual ao de antes, 2253,22 kN.
- Pendente: rodada da OBRA-1 na VI.10 com a correção (PP esperado perto do TQS; a grelha da treliçada passa a ter as
  vigotas pelos blocos, S.5, e os esforços mudam junto).
