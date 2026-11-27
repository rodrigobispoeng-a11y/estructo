# Vigas de concreto armado e vigas protendidas a partir do VigaCalc (P.6e0)

**Situação: VALIDADO** em 13/11/2026 (03h59 UTC): «ok» do Eng. Rodrigo às recomendações da D-280 a D-284; sub-itens no ROADMAP, Fases V e W. Pedido do Eng. Rodrigo em 13/11/2026 (03h49 a 03h53 UTC; 23h49 a
23h53 de 12/11 em Cuiabá).

Fonte lida (somente leitura): repositório `FNSvigas` (VigaCalc 2.0.0), commit `b2f2dfd` (12/11/2026), dois commits
depois do inventário E.1a (`docs/inventario/FNSvigas.md`, `b46b3ca`); a diferença é só a leitura de DXF de protensão
com as camadas do escritório (D73 do app). Documentos do app: `PLANEJAMENTO.md`, `docs/protensao/ESPECIFICACAO.md`,
`DIMENSIONAMENTO.md` e `AUDITORIA.md`. Desenhos do TQS em `REF-TQS\DXF EXEMPLOS` (no computador do Eng. Rodrigo, fora
do repositório): `V_7_4_Armacao_de_vigas.DXF`, `V_7_2_Esquema_grafico_de_vigas.DXF`,
`L_3_9_Elevacao_de_cabos_de_protencao.DXF` e `L_3_8_Tabela_de_aco_protendido.DXF`.

## 1. O pedido

1. O VigaCalc é a base do dimensionamento e do detalhamento de vigas do Estructo.
2. As duas partes do app ficam **separadas**: vigas de concreto armado de um lado; vigas protendidas num **módulo de
   protensão próprio**, que ainda será aprimorado.
3. No modelador, a viga marcada como **protendida** abre, no duplo clique, o **editor de armaduras passiva e
   protendida**; as outras abrem o **editor de vigas de concreto armado**.
4. No editor de vigas protendidas: ver os diagramas, lançar os cabos e gerar o detalhamento, tudo integrado.
5. A montagem de pranchas do VigaCalc **não** entra: todo detalhe de armadura usa o editor comum e as pranchas do P.7,
   no fluxo de emissão DOC-15 a DOC-23 (`docs/interface/PEDIDOS-13-11-2026.md`).

Regras do projeto que valem aqui: esforços do solver próprio (Fase S); opções configuráveis na Central de critérios
(P.8a, catálogo de `estructo/criterios.py`); desenho pelos DXFs do TQS; etapas gráficas com capturas; dúvidas D-280 a
D-299.

## 2. O que o VigaCalc tem

### 2.1 Concreto armado

| Módulo | O que faz | Vai para o Estructo? |
|---|---|---|
| `flexao.py` (581) | Flexão simples, retangular e T, ηc (fck > 40), x/d, armadura dupla, mínima por Md,mín com o W0 real, máxima, M negativo na T | Sim, adaptado (seção 4) |
| `cortante.py` (479), `torcao.py` (225) | 17.4 (modelos I e II, Vc, mínima, espaçamentos, dobradas, suspensão 18.3.6) e 17.5 (seção vazada, interação) | Sim |
| `els.py` (437) | Mr, estádio II, abertura de fissuras, flecha imediata e diferida, vibração | Sim |
| `detalhamento.py` (151), `furos.py` (255) | Barras na seção (camadas, 18.3.2.2, centroide, pele) e furos na alma (13.2.5.1) | Sim |
| `armacao.py` (371) + `viga.py` (2 017) | Armação ao longo da viga no padrão do TQS: posições N, ganchos, ancoragem nos apoios (9.4, 18.3.2.4), corte pelo diagrama decalado (18.3.2.3), estribos por trecho, porta-estribos, quadro | Sim, como regras de geração do ferro inteligente da Fase P |
| `detalhe_tqs.py` (709) | DXF no padrão do TQS (V103): elevação, barras rebatidas, estribos, cortes, forma do estribo | Como especificação do documento (seção 5) |
| `montagem3d.py` (488) | Barras como polilinhas 3D, engarrafamento, colisão | Referência para o 3D da Fase P e o G03A |
| `esforcos.py` (964) | Viga contínua com EI constante | **Não**: só oráculo nos testes (PLANEJAMENTO 9) |
| `memorial.py` (2 874) | Memorial em PDF | Depois, como memorial por elemento (7.4) |
| `dxf.py`, `desenho.py`, `vista3d.py` | DXF R12 à mão, SVG, cena 3D própria | Não (o Estructo tem núcleo 2D e 3D próprios) |
| `app.py`, `interface/`, `acesso_*`, `estilo_*` | Telas Streamlit e conta do site | Não |

Testes: 361 funções de teste no app (408 casos no E.1a), com oráculos do Bastos (flexão, cortante, torção, flecha),
fórmulas clássicas e a viga V16 do TQS (esta vai para o `estructo-baselines`, não para este repositório).

### 2.2 Protendida

| Módulo | O que faz | Vai para o Estructo? |
|---|---|---|
| `protensao_calculo.py` (1 308) | Monocordoalha engraxada (pós-tração **sem aderência**): traçado em parábolas, carga balanceada, perdas (atrito, encunhamento, encurtamento, progressivas 9.6.3.4.2), hiperestático por Hermite, tensões no ato e em serviço, ELU (Δσp de 17.2.2), número de cordoalhas, flecha; edição do traçado (ponto, trecho, simetria) | Sim, no módulo de protensão |
| `protensao_passiva.py` (318) | Passiva da protendida pelo diagrama decalado (D66 do app) | Sim, sobre a armação de concreto armado |
| `protensao_detalhe.py` (603) | Abertura do cabo médio em camadas nas pontas, placas na face (D50 a D58 do app: placa 56 × 130, 8/15 cm entre eixos, folga 2 cm, 50 cm reto, feixes de até 4) | Sim, regras do detalhamento dos cabos |
| `protensao_dxf.py` (614), `protensao_editor.py` (434) | Elevação dos cabos (eixos a 100 cm, ordenadas, cotas das camadas) e corte das ancoragens; editor CAD em JS | Especificação do documento e das ferramentas |
| `protensao_3d.py`, `protensao_ifc.py` | Cordoalhas, ancoragens realistas e passiva em 3D; IFC4 com IfcTendon e IfcTendonAnchor | Referência para o 3D e o IFC (Fase P, 15) |
| `protensao_tqs.py` (539) | Leitura dos DXF de protensão do TQS | Depois, como importador (G04T), com DXF sintético nos testes |
| `protensao_prancha.py` (674) | Montagem de pranchas A1 | **Não** (pedido do Eng. Rodrigo: pranchas do P.7) |
| `assets/protensao/` | DXFs do TQS da obra 0004, prancha e blocos do escritório | **Não** (saídas do TQS e arquivos do escritório) |

## 3. O que o Estructo já tem

- `Viga.protendida` (sim/não) no modelo e nas propriedades da viga; a etapa Protensão do ribbon com a aba «Vigas
  protendidas» (viga isolada, TIP-03), ainda sem motor.
- O sinal `duploClique` da planta (ID do elemento sob o cursor), sem destino para vigas.
- Núcleo de seção dos pilares (`estructo/concreto/secao/`, U.2 a U.4): polígonos, ELU pelos domínios, N-M-1/r. Serve de
  segundo cálculo para a flexão da viga (seção T, armadura em camadas).
- `estructo/concreto/ancoragem.py` (fbd, ℓb, ℓb,nec): o mesmo cálculo de `armacao.py`, já com testes.
- Fase P: núcleo 2D, ferro inteligente (barra, faixa, tipos, tabela e resumo), documento com aplicação
  (`DocumentoDesenho.aplicacao`), DXF com XDATA, `comparar_dxf`; a viga alavanca do P.6a (`estructo/aplicacoes/alavanca*.py`)
  é a aplicação mais próxima de uma viga.
- P.7 e DOC-15 a DOC-23: detalhe gravado no projeto, árvore com miniaturas, duplo clique abre o editor, Verificar com
  cadeado, folha com vistas vivas, emissão em DXF e PDF.
- Solver (Fase S): grelha e pórtico resolvidos por caso de carga, com os resultados por barra; as combinações e
  envoltórias são o G06, ainda não feito.

## 4. Arquitetura proposta

Dois pacotes de domínio e duas aplicações do editor, como pede o item 2 do pedido:

```
estructo/vigas/        concreto armado: seção, verificações, dimensionamento ao longo da viga, armação
estructo/protensao/    módulo de protensão: cabos, traçado, perdas, hiperestático, tensões, ELU, detalhe dos cabos
estructo/aplicacoes/viga*.py            aplicação «Viga» do editor (CA)
estructo/aplicacoes/viga_protendida*.py aplicação «Viga protendida» (passiva + ativa)
```

- **`estructo/vigas/` usa a mesma entrada para tudo**: `VigaEntrada` montada a partir do elemento do modelo (vãos face a
  face, apoios com largura, seção retangular ou T com a mesa colaborante, cobrimento, materiais, furos) e
  `EsforcoViga` (diagramas de M, V e T ao longo do eixo, por combinação ou envoltória, com a **origem**: solver,
  importado do TQS ou digitado). Unidades internas kN e m (ADR-0001); as fórmulas do VigaCalc em kN/cm ficam nas
  funções, com a conversão na borda e teste dimensional. O fator tf → kN segue a D-17.
- **Separação**: `estructo/protensao/` depende de `estructo/vigas/` (a passiva da protendida é a armação de CA com os
  esforços da protensão somados); o contrário nunca. O que é próprio da protensão (cordoalha, ancoragem, perdas,
  traçado) fica só no módulo de protensão, que pode crescer sozinho (lajes protendidas no G13).
- **Roteamento do duplo clique**: viga com `protendida = Sim` abre a aplicação «Viga protendida»; as outras, a
  aplicação «Viga». Trocar o campo depois de detalhar avisa que o detalhe da outra aplicação fica guardado e não é
  apagado. A viga protendida isolada (etapa Protensão, TIP-03) usa a mesma aplicação.
- **Editor de vigas de concreto armado** (aplicação «Viga»): diagramas (M, V, T, envoltória com a decalagem), elevação
  com as posições, cortes, estribos por trecho, tabela e resumo; edição com o ferro inteligente e verificação na hora
  (as barras editadas reverificam flexão, cortante e ancoragem); Verificar e cadeado do DOC-17/DOC-22.
- **Editor de vigas protendidas** (aplicação «Viga protendida»): abas no mesmo editor, sobre o mesmo documento:
  1. Diagramas: M, V, carga balanceada, hiperestático, tensões no ato e em serviço, perdas ao longo do cabo;
  2. Cabos: traçado automático e editável (ponto, trecho, simetria do app), número de cordoalhas, ancoragens;
  3. Passiva: a armação de CA com os esforços da protensão;
  4. Detalhamento: elevação dos cabos com a abertura nas pontas, corte das ancoragens, passiva, tabela de protensão e
     tabela de ferros; tudo atualizado quando o traçado muda.
- **Esforços** (Fase S): o solver entrega os casos por barra; a viga junta as barras do eixo dela (vãos, trechos
  rígidos, faces dos pilares). Antes das combinações do G06, o editor aceita esforços digitados e importados do TQS,
  identificados como tal (regra do G10 no PLANEJAMENTO 16).
- **Critérios na Central** (P.8a), categoria Vigas e uma nova Protensão: os critérios do `parametros.py` do app (γ,
  bitolas por função, cobrimento, d′, porta-estribos, ganchos, critérios de corte e de estribos, limite de flecha,
  etc.) e os da protensão (placa, espaçamentos entre placas, folga, trecho reto, cordoalhas por feixe, μ e k,
  encunhamento, β da carga balanceada, a_sup e a_inf). Valores do app como padrão.

## 5. Desenho

O `detalhe_tqs.py` do VigaCalc foi feito pelo DXF de armadura passiva que o TQS exporta (V103) e tem as mesmas camadas e
alturas do `V_7_4_Armacao_de_vigas.DXF` do `REF-TQS`: título na 222, barras rebatidas na 220 (cor 4), barras dentro da
elevação na 239 (cor 6), estribos na 221, chamadas `n N# %%c Ø C=`, linhas de eixo na 204, «Corte A» à direita com a
forma do estribo e a lista. Captura de uma viga contínua de três vãos gerada pelo app em
`/mnt/project-files/estructo/capturas-P6e0/P6e0-vigacalc-continua.png` (fora do repositório).

Diferenças entre o app e o exemplo do TQS que entram como escopo, não como erro: o TQS desenha furos com detalhe próprio
(«Ver Det. F1», «Corte F1»), cota as pernas dos ganchos com a camada COTAS e põe as barras do corte com rótulo de um
lado só. O app já tem o detalhe do furo.

Proposta (D-283): o documento das vigas segue o `detalhe_tqs` (que segue o TQS), com o formato da família (D-149) para
textos, tabela e resumo; comprimento pela soma das medidas externas arredondadas para cima, como o app e o TQS
(convenção `simples` do P.3a); o DXF do VigaCalc, em casos sintéticos, é a referência de aceite pelo `comparar_dxf`,
com as tolerâncias da seção 10 de REFERENCIA-SAPATACALC. A elevação dos cabos segue o `protensao_dxf` (eixos a 100 cm,
ordenadas do fundo, cotas das camadas, corte «ANC. ATIVA / ANC. PASSIVA») e o `L_3_9` do TQS (escala H 1:50, V 1:20).

## 6. Decisões para o Eng. Rodrigo

| Dúvida | Pergunta | Recomendação |
|---|---|---|
| D-280 | Organização e ordem: Fase V (vigas de concreto armado, gate G10V) e Fase W (vigas protendidas, módulo de protensão, parte do G13), com aplicações separadas no editor? Concreto armado primeiro, protendida depois? | Sim às duas fases; V até o detalhamento editável primeiro, porque a passiva da protendida usa a armação de CA; o cálculo da protensão (W.1 a W.3) pode andar em paralelo |
| D-281 | Motor: trazer os motores do VigaCalc com os testes (flexão, cortante, torção, ELS, furos, armação, protensão), adaptados ao Estructo, ou reescrever? | Trazer, com namespace próprio e os oráculos do Bastos, Lin & Burns e Naaman; a flexão conferida pelo núcleo de seção dos pilares como segundo cálculo; `esforcos.py` só como oráculo |
| D-282 | Fonte dos esforços até o G06 (combinações): esforços digitados e importados do TQS primeiro, e do solver próprio quando houver combinações? | Sim; o contrato `EsforcoViga` nasce com as três origens e o solver por caso já entra para os diagramas, sem dimensionar com ele antes do G06 |
| D-283 | Desenho: padrão do `detalhe_tqs` do app (= DXF do TQS), comprimento pelas medidas externas, aceite contra o DXF do VigaCalc nas tolerâncias da D-149? | Sim |
| D-284 | Escopo da protendida: só monocordoalha engraxada, sem aderência (o que o app faz), com a aderente depois? Leitura dos DXF de protensão do TQS fica para depois? | Sim às duas |

Hipóteses herdadas do app que entram marcadas como conservadoras, sem pergunta agora (D-285): as da seção «Hipóteses a
confirmar» de `DIMENSIONAMENTO.md` (nível 1 com a quase permanente, 0,60 fck em serviço, 70 % de g no ato, passiva
mínima com ativa não aderente, Ap = 0,987 cm², fpyk = 0,9 fptk, evolução das perdas pelo ACI 209R só no gráfico).

## 7. Sub-itens propostos (entram no ROADMAP depois do aceite)

**Fase V — Vigas de concreto armado (gate G10V)**
- V.1 `VigaEntrada` a partir do elemento do modelo (vãos face a face, apoios, mesa colaborante 14.6.2.2, furos) e
  `EsforcoViga` com as três origens; oráculo à mão.
- V.2 Seção: flexão retangular e T (motor do app, testes do Bastos), com o núcleo de seção como segundo cálculo.
- V.3 Cortante, torção, suspensão e dobradas (17.4, 17.5, 18.3.6).
- V.4 ELS: fissuração e flecha (17.3), vibração. **D-287**: o ELS é verificado pela grelha do pavimento, como no TQS,
  não na viga isolada (V.4b).
- V.5 Dimensionamento ao longo da viga: seções de cálculo, envoltória decalada (18.3.2.3), redistribuição (14.6.4.3).
- V.6 Armação: posições, ancoragem nos apoios, corte das barras, estribos por trecho, porta-estribos, pele e furos,
  como ferros inteligentes da Fase P (oráculo: contas à mão e o app em casos sintéticos).
- V.7 Documento da viga: elevação, barras rebatidas, estribos, cortes, forma do estribo, tabela e resumo; captura.
- V.8 Aplicação «Viga» no editor, aberta pelo duplo clique na viga; edição com reverificação; reconciliação quando o
  modelo muda; Verificar e cadeado (DOC-17, DOC-22); miniatura na árvore (DOC-15).
- V.9 Critérios de vigas na Central (P.8a).
- V.10 3D das barras e interferências (Fase P, G03A).
- V.11 [validação] Caso comparativo com o DXF do VigaCalc nas tolerâncias aceitas.
- V.12 Memorial da viga (7.4), com o conteúdo do memorial do app.

**Fase W — Vigas protendidas (módulo de protensão, G13)**
- W.1 Cordoalha, cabo e traçado (parábolas, edição por ponto, trecho e simetria), com oráculo à mão.
- W.2 Perdas, carga balanceada e hiperestático (Lin & Burns, Naaman, testes do app).
- W.3 Tensões no ato e em serviço, ELU, número de cordoalhas, flecha.
- W.4 Passiva da protendida sobre a armação da Fase V (diagrama decalado).
- W.5 Detalhe dos cabos: abertura nas pontas, placas na face, feixes (regras D50 a D58 do app como critérios).
- W.6 Documento: elevação dos cabos, corte das ancoragens, tabela de protensão, passiva; captura.
- W.7 Aplicação «Viga protendida» (abas Diagramas, Cabos, Passiva, Detalhamento), aberta pelo duplo clique na viga
  marcada como protendida; também pela etapa Protensão (viga isolada).
- W.8 Cordoalhas e ancoragens em 3D; IFC (IfcTendon, IfcTendonAnchor).
- W.9 [validação] Caso comparativo com o DXF do VigaCalc (elevação dos cabos) nas tolerâncias aceitas.
