## 13/12/2026 — EM.10 Comandos no editor de folhas quase na hora

Pedido do Eng. Rodrigo (13/12): deixar quase instantâneo o editor de folhas. 3º ranking de desempenho, itens 1 e 3.

Medida da base (EM.9, PR #1545; nuvem, xvfb, até o quadro): mover um detalhe custava 0,4 a 0,6 s por folha aberta.
Cada comando redesenhava todas as folhas abertas do zero (carimbo, molde do template, tarja, relação), a folha da
frente duas vezes, e o painel Propriedades era trocado pelo «Nada selecionado» e de volta (setWidget/takeWidget).

O que mudou (EM.10):
- `tela_inicial.redesenhar_folhas`: só a folha à frente (ou visível); as outras ficam com `redesenhar_pendente` e se
  redesenham no `AbaFolha.showEvent`.
- `VistaFolha.redesenhar`: compara o plano da folha (papel, dados do carimbo, critérios, moldes do template e da tarja,
  marca d'água, relação do aço, conflitos e a chave de cada documento) com o do último desenho; se só posição, origem,
  escala ou recorte de vistas mudou, reposiciona os itens que já estão na cena (`_no_lugar`); senão, o desenho inteiro
  de antes (`_redesenhar_tudo`). A ordem dos itens não muda: a tela sai igual.
- `mover`, mover várias e chamada: o segundo desenho só se ninguém desenhou (`_executar_e_redesenhar`).
- `janela._ao_selecionar` com a folha à frente mostra o painel da folha (também depois do Ctrl+Z, que deixava o vazio);
  `inspector.limpar` não troca o widget vazio; `PainelPropriedadesFolha.atualizar` não remonta o mesmo painel.
- `template_escritorio.arquivo_particular`: o disco olhado uma vez por leitura da folha (`folha.memoria`).

Resultado (P50, ms, mover um detalhe 0,5 mm, até o quadro):

| Folhas abertas | OBRA-7 base | OBRA-7 nova | OBRA-3 base | OBRA-3 nova |
|---|---|---|---|---|
| 1 | 379 | 46 | 496 | 38 |
| 2 | 629 | 138 | 531 | 66 |
| 4 | 812 | 127 | 824 | 125 |
| 8 | 1.075 | 92 | 1.038 | 71 |

Depois do quadro segue a conferência em passos (M5, blocos de ~9 ms), como antes; na base ela caía dentro do tempo
do comando. Imagens das 8 folhas de cada obra depois de mover detalhes: iguais à base pixel a pixel (e iguais a um
desenho do zero). DXF e PDF de 4 folhas da OBRA-3 (um de cada tipo): iguais.

Testes: `tests/test_folha_comandos_em10.py` (oráculo: o desenho inteiro de antes, pixel a pixel).
Roteiros: privado/DESEMPENHO/em10/.

Pendências: a 1ª folha aberta monta os 509 documentos (`{d.id: d for d in edificio.documentos}` em
`vistas_impressas`, M10). EM.11 (perspectiva na tela pela imagem da emissão) vai no PR seguinte, empilhado.
