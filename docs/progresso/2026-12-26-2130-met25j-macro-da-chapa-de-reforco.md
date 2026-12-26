## 26/12/2026 — MET.25j: macro da chapa de reforço da alma do pilar

- Macro nova na barra das ligações, «Reforço da alma» (RA1, RA2…): basta clicar no pilar. Entram as vigas que chegam às mesas dele, com duas chapas por nó e a solda nas duas mesas.
- As medidas saem prontas para a verificação do nó aceitar (NBR 8800:2024, 5.7.7.2; D-3927). No pilar de altura variável, a borda acompanha a mesa (D-3921).
- Os enrijecedores da chapa de topo, da viga soldada, do joelho e os avulsos encurtam sozinhos até a face da chapa e são soldados nela. Apagada a chapa, voltam à alma.
- A verificação das soldas aceita o enrijecedor que nasce na chapa e confere a chapa com a força dele (D-3926).
- A porca que bate na chapa e a peça que a atravessa saem em aviso no painel.

Revisão independente: reprovada na 1ª rodada, aprovada na 2ª. Achados corrigidos, cada um com teste: a viga parafusada no enrijecedor sumia da conta; o cordão da chapa contava inteiro duas vezes no nó com
vigas dos dois lados; a macro não achava a viga inclinada do beiral; a borda da chapa ficava errada no pilar variável com joelho; o joelho lançado depois da chapa não encostava nela.

Testes: `tests/test_macro_reforco_da_alma_met25j.py`, com as contas à mão. Capturas: `docs/capturas/met25j-*`, por `tools/bench/capturar_met25j.py`.

Pendências: resistência da solda da mesa inclinada da mísula, que continua «Não verificada»; levar ao 3D a chapa de reforço da calculadora; mísula na altura automática da chapa.

Tela aprovada pelo Eng. Rodrigo em 26/12/2026.
