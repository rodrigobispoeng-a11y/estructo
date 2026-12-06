## 06/12/2026 — LP.3a: modo Elevação do editor de lajes protendidas (esforços, perfil e número de cabos)

Frente «Lajes protendidas» (thread «Fazer o modo Elevação das lajes protendidas»). A LP.3 foi quebrada em LP.3a (este
item), LP.3b (modos Tensões, Armaduras, Fissuração e Perdas) e LP.3c (edição do perfil: excentricidade num ponto,
parábolas, espelhar, catálogo).

- `estructo/lajes/elevacao_rpu.py` (sem Qt): pontos notáveis pela envoltória da RPU (`lajes.esforcos_rpu`), perfil
  parabólico (semi-parábola nas pontas, parábolas invertidas com inflexão nos apoios) gravado como o cabo por pontos do
  `protensao.vpro` (a cúbica de Hermite com as tangentes da parábola é a própria parábola), força por cabo
  (NBR 6118 9.6.1.2.1 b), Mcab = Pinf·(k − e) e Pinf·(k + e), número de cabos pelos esforços (quase permanente, fibras
  sem tração), pelo espaçamento máximo e pela compressão média de 1 MPa (20.3.2.1) e pelo espaçamento mínimo (20.3.2.3).
- `lajes.esforcos_rpu`: `finalidade=None` extrai todas as combinações; `EnvoltoriaRpu.por_metro` e `subconjunto`.
- Editor: Geral › Modo › Elevação e a aba Elevação (Planta, Esforços, lista de combinações, «Detalhar outra RPU» com
  clique na planta, «Recalcular perfil»); a vista `estructo_ui/janelas/elevacao_rpu.py` com o arranjo do EAGLPRO
  (momentos, perfil do cabo, linhas de Mcab e M, painel da RPU) e as cores do editor de lajes; os avisos do número de
  cabos na lista de mensagens, como a linha de comando do TQS.
- Hipóteses em D-1153.

Testes: `tests/test_lajes_protendidas_elevacao.py` (força, excentricidade do TQS, contínua de dois vãos, parábolas
conferidas à mão, número de cabos por cada critério, Mcab zera as fibras) e dois testes novos em
`tests/test_lajes_protendidas_editor.py`. Capturas em `lajes-protendidas/capturas-estructo/lp3a-*.png` na pasta do
projeto, lado a lado com a captura 06 do TQS. Pendente: ok visual.

Ajustes do Eng. Rodrigo (06/12/2026, 02h00–02h07 UTC):
- Unidades nas linhas do pé: pedidas e depois retiradas (02h55 UTC), pois o título do quadro de momentos já as
  indica; os rótulos ficam `s (m)`, `Mcab`, `Mmáx`, `Mméd`, `Mmín`.
- Cores do quadro de momentos como as do TQS: verde = Mcab (uma curva só, do lado do cabo: `mcab_do_cabo`),
  vermelho = momento médio na largura, magenta = máximo e ciano = mínimo por metro ao longo do corte, com legenda.
- A linha tracejada do perfil é o CG da seção, e a seção varia ao longo da RPU: `Secao` (retângulos do corte na
  largura da RPU/RTE pelas lajes atravessadas, com rebaixo; na nervurada, capa nos vazios e espessura toda nas
  nervuras e regiões maciças), A, CG, I, Wi/A e Ws/A; o perfil, o Mcab e o número de cabos usam a seção de cada
  estação (D-1153, itens 6 e 7).
- Editar a excentricidade refaz o Mcab na hora: os pontos do cabo se arrastam na elevação e o duplo clique pede o
  valor («Excentricidade num ponto»), dentro do cobrimento (`ElevacaoRpu.definir_excentricidade`).
- Apoios desenhados como na elevação de armadura de vigas: faces da viga/pilar descendo da laje e linha de
  interrupção (`apoios_na_rpu`: vigas e pilares atravessados pelo eixo da faixa; pilar prevalece sobre a viga);
  o fundo da laje não passa sobre o apoio.
- Cabo na cor do diagrama correspondente (verde do Mcab), para a associação ser imediata.
- Fundo da laje interrompido nos apoios. Os quadros de momentos e do perfil terminam exatamente nas pontas da RPU.
- Botão «Dados da seção» (Elevação › Editar), como a janela «Dados de seção T ou I» do EAGLPRO: os trechos de seção
  da RPU (`ElevacaoRpu.trechos_de_secao`), o desenho da seção e as propriedades por metro (ycg da face inferior, A, I,
  Ws, Wi e a largura equivalente). Só conferência; a seção vem das lajes do modelo.
