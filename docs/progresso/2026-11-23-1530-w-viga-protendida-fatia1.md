## 23/11/2026 — W.1 a W.8 (fatia 1): viga protendida biapoiada, do modelador ao detalhe (thread «VIGA PROTENDIDA»)

Pedidos do Eng. Rodrigo em 23/11/2026 (14h04 a 14h11 Cuiabá): trazer o cálculo e o detalhamento de cabos do VigaCalc
(FNSvigas); passiva da protendida exatamente no modelo das vigas de concreto armado; editor = o editor de armaduras
comum com uma aba de protensão; «Diagramas da viga» integrada à elevação dos cabos; viga marcada no modelador; fck dos
protendidos nos Dados do edifício e marca «Protendido» por pavimento (D-530).

### O que mudou
- **Motor**: `estructo/protensao/vigacalc/` = os módulos do VigaCalc sem mudança de regra (FNSvigas e5470c7), com 64
  testes do app; os 39 que usam os DXFs de obra ficam só no app.
- **Modelador (W.0)**: «Protensão» nas propriedades da viga (Não / Viga protendida / Viga faixa protendida; o antigo
  «Protendida» migra). Dados do edifício › Materiais: «Concreto de elementos protendidos» (padrão C35); aba Pavimentos:
  coluna «Protendido» (vigas e lajes do pavimento com esse fck; pilares com o deles). D-530 decidida, D-531 aberta.
- **Cálculo (W.1–W.4)**: a grelha do pavimento dá as cargas por natureza (G, Q) tiradas da cortante; o VigaCalc
  dimensiona (perdas, hiperestático, tensões no ato e em serviço, ELU, nº de cordoalhas); a passiva vira momento
  equivalente e passa pelo mesmo `dimensionar_viga`/`armar_viga` das vigas de concreto armado, com a mínima da
  protendida. Entra no processamento global (Dimensionar e Detalhar). Só biapoiada nesta fatia (D-532).
- **Detalhe (W.5–W.6)**: o documento «armadura_viga» da passiva com, abaixo e alinhada em x, a elevação dos cabos do
  VigaCalc (abertura nas pontas, placas, feixes, eixos a cada 100 cm com ordenadas, cotas) e o corte das ancoragens.
  Textos do VigaCalc reposicionados pela largura na Romans; níveis «Protensão: …» nas camadas do escritório.
- **Editor (W.7)**: aba «Protensão» no editor de armaduras (a viga protendida abre nela): elevação do cabo (ponto e
  trecho reto, valem no cálculo), eixos, seções, cotas, ancoragem ativa/passiva/sem, mover camada de placas, encontro,
  curvas de transição, apagar, restaurar. Gravadas na viga (`protensao_ajustes`, `cabo_edicoes`) pelo comando
  `alterar`, com desfazer; o detalhe se refaz pelo cálculo.
- **Diagramas da viga (W.8 local)**: na protendida, a elevação do cabo médio sob o esquema da viga (arrastar puxa o cabo,
  a protensão se recalcula), o momento da protensão Mp e as tensões nas fibras por combinação com os limites; clique em
  qualquer x mostra a verificação da seção (cabo, e, P∞, Mp, σ inf/sup contra os limites, passiva, Md); «Gravar cabo
  na viga».

### Testes
tests/protensao_vigacalc (64), test_protensao_w0, test_protensao_w1_processamento, test_protensao_w7_editor,
test_protensao_w7_editor_tela, test_protensao_w8_diagramas, mais os de editor, diagramas e ferramentas tocados.

### Pendências
- Tabela de protensão na prancha (W.6) e critérios de protensão na Central (parâmetros hoje nos padrões do app).
- Viga contínua (fatia 2), leitura do cabo médio do TQS, 3D/IFC (W.8 do ROADMAP), calculadora (W.10).
- D-531 (viga faixa protendida) e D-532 (Vp na cortante; modelo isolado) para o Rodrigo.
- O nome de W.8 no ROADMAP (3D/IFC) segue em aberto; a integração com os Diagramas foi feita junto do W.7.
