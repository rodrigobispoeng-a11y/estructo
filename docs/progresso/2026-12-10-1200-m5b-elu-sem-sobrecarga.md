## 10/12/2026 — M5b (revisão do código): ELU sem refazer a chave da seção a cada plano (resultado idêntico)

Continuação do M5. Perfil dos pilares do edifício-modelo depois do #1206: a busca de t nas 25 direções da varredura
(brentq) é metade do tempo; cada plano integrado passava por `memoria` → `_geometria` (chave com as identidades da
seção, montada a cada chamada) duas vezes e buscava a faixa da direção de novo.

O que mudou: `elu._ruina_na_direcao` (a memória, a faixa e os dados da integração buscados uma vez por direção),
`elu._plano_na_faixa` (o plano de ruína com a faixa em mãos), `integracao._resultantes_geo` (a conta de `resultantes`
com os dados da `_geometria` em mãos). Mesmas contas, na mesma ordem.

Medido no edifício-modelo contra a main 4c3f8a9: texto canônico do global IGUAL (SHA-256 d88b381e…); pilares
412 → 401 s (−3 %; as duas rodadas ao mesmo tempo).

Tentado e descartado: Newton com derivada numérica no lugar do brentq da busca de t (média de 6 integrações duplas
por busca, contra ~8 isoladas do brentq: ficou 70 % mais lento na bancada, porque N(t) tem quebras entre os trechos
da parábola-retângulo). A uniformização entre lances (26 % do perfil) refaz 36 arranjos mais pesados que ainda não
tinham sido verificados: é conta nova, não repetição.
