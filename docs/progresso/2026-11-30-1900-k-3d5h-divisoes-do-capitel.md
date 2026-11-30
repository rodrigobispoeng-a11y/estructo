## 30/11/2026 — K.3d5h: divisões adicionais do capitel da nervurada, como o TQS (D-1075)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência do #869.

- A FZ baixa dos pilares internos do Piso 2 aparecia também em G e Q: não era a carga (o PP total e o da região
  maciça fecham) e sim a rigidez em volta do capitel. O .GRE tem uma linha a meio caminho entre as nervuras em toda a
  parte maciça em volta do capitel («Divisões adicionais p/discret capitéis» = 1 no LAJEPLAN); o Estructo só tinha a
  linha do pilar (D-1073).
- `analitico/grelha.py`: `linhas_dos_capiteis` põe essas linhas (critério `grelha_capitel_divisoes_adicionais`, 1),
  só na parte maciça (`regiao_da_linha`) e no trecho que passa pelo capitel (`trechos_do_pilar`).
- Resultado (PP, kN; TQS / antes / agora): P7 170,0 / 153,4 / 164,4; P9 164,3 / 149,4 / 159,9; P8 144,4 / 135,2 /
  135,8; pilares de borda a até 4 % (antes 8 a 15 %). Os cantos pioram (P1 de +13 % para +30 %): K.3d5i.
- Teste: `test_divisoes_adicionais_do_capitel` (oráculo à mão pelas nervuras e vazios da fôrma ATEX 61/21 do L.10n4).

Pendências: K.3d5i (cantos e P8), rodada R4 da ponte.
