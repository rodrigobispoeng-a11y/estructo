## 15/12/2026 — IU.F107: domínio do apagar viga mais barato (cópia da nervura e ajuste das lajes)

Continuação da frente «Cortar os tempos do modelador» (Eng. Rodrigo, 14/12/2026: comandos ≤ 50 ms; resultado idêntico).

No OBRA-7 LAZER, apagar a viga do meio (com `propagar`) passava ~40 ms no domínio, antes de a tela mexer. Três cortes,
todos sem mudar resultado:

- `NervuraLaje.__deepcopy__`: a lista dos vazios (1.644 na maior laje) é copiada vazio a vazio sem o `deepcopy`
  genérico (objeto novo com os mesmos números, `memo` respeitado; vazio fora do comum vai pelo `deepcopy`). Cópia de
  uma nervura 2,4 → 1,1 ms; o comando copia cada nervura vizinha ~10 vezes (ajuste, histórico, aplicar).
- `contorno_coberto` só com os trechos de eixo cuja caixa encosta na caixa do contorno (os de longe não mudam a
  resposta de `_lado_coberto`); `apoio_por_lado` reaproveita a triagem da mesma lista de faixas (conferida por valor);
  `_dividir_lajes_cruzadas` só mede a área em comum dos painéis com caixa encostando na da laje.
  `ajustar_lajes` 20 → 10 ms (Python puro, coleta desligada).

Medida no programa (ui4d, nuvem, OBRA-7 LAZER, P50 até o 1º quadro): apagar viga 108 → 92 ms (comando 69 → 54).

Conferência: `tools/bench/ajustar_lajes_iguais.py` (apagar, mover e grip de viga nos 3 pavimentos maiores de 3 obras
reais: diferença ajustada e pavimento depois de executar, desfazer e refazer) deu as mesmas 355 linhas na main e no
ramo. Testes com oráculo (o `deepcopy` genérico e as contas de antes sem os atalhos):
`tests/test_dominio_apagar_viga_iu_f107.py`.

Pendências (fila do HANDOFF, seção B): no apagar viga do LAZER ainda vêm antes do 1º quadro a árvore (~7 ms), a
seleção duas vezes (~8 ms) e a pintura (~36 ms, vigas vizinhas compridas refeitas); depois grip LAZER e lançar pilar.
