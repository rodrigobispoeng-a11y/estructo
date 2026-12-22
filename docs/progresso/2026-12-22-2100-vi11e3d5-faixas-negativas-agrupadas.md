## 22/12/2026 — VI.11e3d5: negativo de continuidade em faixas, como o TQS (D-2468)

- O apoio entre duas maciças é agrupado por comprimento e depois por momento, com 50/20/50/20. Critério ligado por padrão.
- A planta negativa divide a largura quando um lado tem 1,00 m ou mais e economiza 10 % ou mais, com a cota de cada faixa.
- Corrigida a torção de Wood–Armer entre o eixo e a face da viga: linhas dos cantos até 10 % abaixo do TQS (D-2466).
- Desenho: a faixa parcial escrevia a largura da laje inteira; agora escreve a dela, e a linha não fica sobre barra paralela.
- Testes: as fixtures de função do conftest com `MonkeyPatch` próprio deixavam um critério antigo ligado no resto da sessão
  (`cargas_laje_pela_malha`); passaram a usar o `monkeypatch` do teste.
- Placar da EST-OP-LAJES: 1711/17 → 1713/15.

Planta aprovada pelo Eng. Rodrigo em 22/12/2026 (cartão, 21h16 UTC).

**Pendências:** em 4 dos 7 apoios uma linha a menos de 1 % do limite cai do outro lado
(L1–L4: a segunda linha do pico com As 18 % abaixo da FAN). Percentual não se ajusta.
