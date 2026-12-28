## 27/12/2026 — MET.25p: viga por chapa de topo na alma do pilar

- A aba «Soldas» confere a alma do pilar também na viga ligada por chapa de topo parafusada nela, com ou sem mísula: flexão e punção nos parafusos que puxam, flexão e punção na mesa que
  empurra e, havendo enrijecedor por trás, a chapa, as soldas dele e a alma entre ele e os parafusos (D-4004). O resultado sai na solda da viga com a chapa.
- O enrijecedor atrás da alma diz em que solda a força dele se confere.
- A macro «Chapa de topo» recusava o par quando o pilar acabava a menos de 1,35 m da viga: ligava também o topo do pilar na viga. Agora só liga a viga nele.

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: a força da linha que só uma das duas chapas opostas prende sumia; a diagonal na viga com mísula não entrava; as linhas
de dentro das duas mesas, entre dois enrijecedores, não se conferiam juntas; na emenda do pilar o resultado dependia da ordem das peças; e o tubo com chapa do outro lado só avisava. Na 2ª:
a emenda na chapa de uma viga longe impedia a verificação, corrigido.

Testes: `tests/test_chapa_de_topo_na_alma_met25p.py`, com as contas à mão. Capturas: `tools/bench/capturar_met25p.py`.

Pendências: a flexão da chapa e os parafusos ficam na calculadora de ligações; a chapa soldada na alma sem parafusos; a parede do pilar de tubo.

Tela aprovada pelo Eng. Rodrigo em 27/12/2026.
