## 27/11/2026 09h00 — Viga protendida: fretagem atrás das placas (D-536)

Pedido do Eng. Rodrigo (27/11/2026): «falta o detalhe de armadura de fretagem»; «a fretagem deve ser gancho em U atrás
da placa»; detalhe genérico das ancoragens enviado como modelo («vista lateral em corte da viga/laje»).

O que mudou:
- `estructo/protensao/fretagem.py` (novo): Tbd pelo prisma simétrico de Leonhardt por placa e direção (NBR 6118:2023,
  21.2.3), Pd = γp·P0 (γp = 1,2, hipótese conservadora), nº de U por cálculo × arranjo; geometria do U ø10 do detalhe
  genérico (5 cm atrás da placa, pernas de 25 cm, transversais nos cantos e a 15 cm).
- `estructo/protensao/desenho.py`: «DETALHE DA FRETAGEM» em 1:10 abaixo da elevação dos cabos (vista lateral em corte
  da ponta, placa, pocket, cordoalhas, U, transversais, cotas 5/25/15, altura do U, chamadas); U e transversais também
  na elevação dos cabos; marcas seguintes às da passiva, na tabela de ferros.
- 3D realista e colisão: U e transversais como barras (`colisao.colocacao.barras_protensao`); sem nenhuma ocorrência
  na fretagem contra estribos (gancho de 135°), longitudinais, pele e cordoalhas.
- Critérios «Vigas: protensão»: `protensao_fretagem_phi` (10), `_gama_p` (1,2), `_min` (2), ligados ao detalhe pelo
  `vigas_do_modelo.criterios_protensao`.
- Testes: `tests/test_protensao_fretagem.py` (cálculo à mão de P0, Tbd e As, geometria, tabela, colisões);
  contagens de critérios e de objetos do documento atualizadas pelos 3 critérios e pelos objetos novos.

Pendências: ok visual do Eng. Rodrigo (capturas 07, 08, 10, 11 em estructo/viga-protendida-27-11/); D-536 hipóteses
1, 3, 4, 6 a 8; suíte completa só depois do ok.
