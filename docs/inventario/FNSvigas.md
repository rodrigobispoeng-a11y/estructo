# Inventário: FNSvigas (VigaCalc)

**08/11/2026 • Item E.1a do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/FNSvigas` (GitHub), ramo `main` |
| Commit conferido | `b46b3ca` (05/11/2026), 155 commits |
| Nome e versão | VigaCalc 2.0.0 (antigo FNSvigas 1.0.1, Tkinter) |
| Pilha | Streamlit 1.64, Python 3.11 ou mais novo (rodado em 3.13) |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\FNSvigas`: **não comparada**: este inventário leu o GitHub. Antes de trazer código, comparar o commit da pasta com `b46b3ca` (a pasta do PC pode ser lida só para leitura, como no BlocoCalc) |
| Cópia dentro do FundaCalc | `fundacalc/apps/calcvigas/` (seção 6) |

Tamanho: 79 arquivos `.py`, cerca de 17 mil linhas nos módulos da raiz. O maior é `memorial.py`, com 2,9 mil linhas.

## 2. Módulos

Coluna "Qt/Streamlit": **não** quer dizer que o módulo é cálculo puro e pode ser levado para o `estructo/`.

| Módulo | Linhas | O que faz | Depende de | Qt/Streamlit | Testes |
|---|---|---|---|---|---|
| `flexao.py` | 581 | Flexão simples, seção retangular e T: domínios, ηc para fck > 40 MPa (8.2.10.1), ductilidade x/d (14.6.4.3), armadura dupla, mínima por Md,mín (17.3.5.2.1), máxima | `parametros` | não | `test_flexao` (16), `test_bibliografia` (Bastos) |
| `cortante.py` | 479 | Cortante 17.4: bielas, Vc, modelos I e II, mínima, espaçamentos | `flexao`, `parametros` | não | `test_cortante` (28, Bastos) |
| `torcao.py` | 225 | Torção 17.5: seção vazada, TRd2, interação com cortante; seção T repartida por a³·b (D37) | `cortante`, `flexao` | não | `test_cortante` |
| `els.py` | 437 | ELS 17.3: Mr, estádio II, abertura de fissuras, flecha imediata e diferida | `flexao` | não | `test_els` (16, Bastos) |
| `esforcos.py` | 964 | Viga contínua pelo método dos deslocamentos, **EI constante**, apoios simples internos, engaste, pilar (engaste elástico 14.6.7.1) ou balanço nas pontas; envoltória com q alternada; deformada | — | não | `test_esforcos` (18, fórmulas clássicas) |
| `detalhamento.py` | 151 | Barras na seção: camadas, espaçamento livre (18.3.2.2), centroide | `parametros` | não | 2 |
| `armacao.py` | 371 | Armação ao longo do vão no padrão do TQS: posições N, ganchos, ancoragem (9.4, 18.3.2.4), corte pelo diagrama decalado (18.3.2.3), estribos, quadro de aço | — | não | `test_armacao` (11, viga V16 do TQS e contas à mão) |
| `montagem3d.py` | 488 | Barras como polilinhas 3D no eixo, engarrafamento nas emendas, colisão (D48) | `armacao`, `detalhamento` | não | 1 |
| `furos.py` | 255 | Furos na alma (13.2.5.1) e dimensionamento por dois banzos (D67) | — | não | 1 |
| `leitura.py` | 143 | Leitura pontual de esforços e armadura ao longo da viga | vários | não | 1 |
| `viga.py` | 2017 | Orquestra o cálculo da tela (flexão, cortante, torção, ELS, armação); dados no formato da sessão (`VIGA`) | todos os motores | não | 14 |
| `parametros.py` | 98 | Critérios padrão e tabelas da norma (dataclass `Criterios`) | — | não | 6 |
| `projeto.py` | 123 | Arquivo `.json` versionado (`versao_arquivo` 1) com validação campo a campo | `parametros`, `viga` | não | 1 |
| `desenho.py` | 912 | Seção, diagramas e elevação em SVG | `armacao`, `esforcos`, `flexao` | não | 3 |
| `dxf.py` | 268 | DXF R12 escrito à mão, camadas do escritório (D33) | `armacao`, `desenho` | não | 9 |
| `detalhe_tqs.py` | 709 | DXF no padrão de desenho do TQS (camadas, alturas e cores da V103) | `ezdxf`, `armacao` | não | 2 |
| `memorial.py` | 2874 | Memorial em PDF no padrão da família | `reportlab`, motores | não | 3 |
| `protensao_calculo.py` | 1308 | Viga protendida com **monocordoalha engraxada** (pós-tração sem aderência): traçado em parábolas, carga balanceada, perdas (atrito, encunhamento, encurtamento, progressivas 9.6.3.4.2), hiperestático por elementos de Hermite, tensões no ato e em serviço, ELU, flecha | `numpy`, `esforcos`, `els`, `flexao` | não | `test_protensao_calculo` (23: Lin & Burns cap. 10, Naaman cap. 4, contas à mão) |
| `protensao_passiva.py` | 318 | Passiva da protendida com o diagrama decalado (D66) | `numpy`, motores | não | 1 |
| `protensao_detalhe.py` | 603 | Ancoragens na face, abertura do cabo médio (D50 a D57) | — | não | 6 |
| `protensao_tqs.py` | 539 | **Leitura** dos DXF de protensão exportados pelo TQS (`PRO####E.DXF`, `PRO####T.DXF`, `*-ARM-PASSIVA-TQS.dxf`) | `ezdxf` | não | 8 |
| `protensao_dxf.py`, `protensao_editor.py`, `protensao_prancha.py` | 614, 434, 674 | Elevação dos cabos em DXF, cena do editor CAD (JS), montagem de prancha A1 | `ezdxf`, `matplotlib` | não | 5, 1, 1 |
| `protensao_3d.py`, `protensao_ifc.py` | 496, 219 | Modelo 3D da protendida e IFC4 (IfcBeam, IfcReinforcingBar, IfcTendon, IfcTendonAnchor) | `ifcopenshell` | não | 1, 1 |
| `vista3d.py`, `desenho_protensao.py` | 376, 220 | Cena 3D (canvas próprio) e gráficos SVG | motores | não | 1, 0 |
| `app.py`, `interface/*` | ~4,6 mil | Telas Streamlit, editores JS (`editor_cabo`, `editor_protensao`, `vista3d_protensao`) | `streamlit`, `pandas` | **sim** | `test_app` (AppTest) |
| `estilo_estructocalc.py`, `acesso_estructocalc.py` | 205, 141 | Identidade visual da família; conta do site EstructoCalc | `streamlit`, `itsdangerous` | **sim** | 1, 0 |

Os imports são planos (`import parametros as pm`, `import viga`). Para entrar no Estructo, cada módulo precisa ganhar namespace próprio, como pede o PLANEJAMENTO 9.

## 3. Unidades e sinais

- **Tela:** cm, MPa, tf e tf·m. **Cálculo interno:** kN, cm e kN/cm². A conversão é `Criterios.kn_por_tf = 10,0`, editável (D2). O Estructo usa kN no núcleo (ADR-0001) e tf na tela: a conversão do VigaCalc fica na borda, mas o fator diverge (10 contra 9,80665): ver D-17.
- **Esforços** (`esforcos.py`): m, tf e tf/m na entrada. Carga para baixo é positiva; o momento é positivo quando traciona a face inferior; V = dM/dx.
- **Flexão:** momento positivo traciona a face inferior (mesa da T comprimida). d′ é medido da face tracionada ao centroide da armadura tracionada; o d′ da comprimida é separado.
- **Armação e protensão:** x ao longo da viga a partir da face externa do apoio esquerdo (ou da face inicial do cabo); y a partir do fundo; z na largura. O IFC troca os eixos para X ao longo, Y na largura e Z para cima, em metros.
- **Norma:** o código cita "NBR 6118:2026". No Estructo a edição é a **2023 com a Emenda 1 de 2026**. Os itens citados são da 2023, e a nota da `DIMENSIONAMENTO.md` confirma isso. Ao trazer o código, trocar o rótulo e conferir cada item contra o delta E.4.

## 4. Testes rodados

**Resultado:** 408 testes passaram, em 75 s. Nenhum falhou ou foi pulado. Ambiente: Python 3.13.18, Linux, pytest 9.2.0, com as versões do `requirements.txt`. Comando: `python -m pytest -q`.

Oráculos independentes que já existem:
- Bastos, "Flexão normal simples: vigas" (UNESP, out. 2023), páginas citadas em cada teste.
- Bastos, apostilas de cortante (nov. 2023) e de torção (mai. 2024).
- Bastos, flecha e fissuração da apostila de vigas.
- Lin & Burns cap. 10 e Naaman cap. 4 (protensão).
- Fórmulas clássicas de viga de um tramo.
- Viga V16 do TQS (armação).

O teste da V16 depende de um detalhamento do TQS. **Ao trazer o teste, a referência vai para o `estructo-baselines`.**

## 5. Dependências e licenças

| Pacote | Versão fixada | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra no Estructo | telas |
| pandas | 3.0.6 | BSD-3 | Sim | telas |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra (conta do site) | `acesso_estructocalc` |
| reportlab | 5.0.1 | BSD | Sim | memorial |
| pypdf | sem versão | BSD-3 | Sim | testes do memorial |
| ezdxf | 1.4.5 | MIT | Sim | DXF do TQS e da protensão |
| ifcopenshell | 0.9.0.post1 | LGPL-3.0 | Sim, com ligação dinâmica | IFC da protendida |
| matplotlib | 3.11.2 | PSF/BSD (licença própria, permissiva) | Sim | prancha |
| numpy | sem versão (vem com pandas) | BSD-3 | Sim | protensão |

Não há dependência GPL ou AGPL.

## 6. Cópias divergentes

`fundacalc/apps/calcvigas/` (repositório FundaCalc, commit `3652c66`) é uma cópia do VigaCalc embutida no FundaCalc. Comparação arquivo a arquivo:

- 7 arquivos são idênticos: `armacao`, `esforcos`, `furos`, `estilo_estructocalc`, `protensao_detalhe`, `protensao_prancha` e `protensao_tqs`.
- Os outros 25 diferem **só nas linhas de import** (`from apps.calcvigas import ...`).
- Fora dos imports, mudam só três arquivos: o nome do programa na docstring de `parametros.py`, duas linhas de `app.py` e quatro de `acesso_estructocalc.py`.
- Não há divergência de cálculo.

**Fonte para trazer código:** o repositório FNSvigas. A cópia do FundaCalc é derivada dele.

## 7. Segredos e o que não entra no Estructo

- `acesso_estructocalc.py` lê `SEGREDO_SESSAO`, `SUPABASE_URL`, `SUPABASE_CHAVE_SECRETA`, `CARENCIA_DIAS` e `URL_SITE` de `st.secrets` ou do ambiente. **Não há valor gravado no código.** O módulo é o controle de acesso do site e **não entra** (CLAUDE.md).
- `assets/protensao/exemplo/` tem **saídas do TQS**: `PRO0004E.DXF`, `PRO0004T.DXF` e três `*-ARM-PASSIVA-TQS.dxf` da obra 0004. Os testes de `protensao_tqs.py` dependem delas.
  - **Não podem vir** para este repositório.
  - Testes equivalentes no Estructo usam DXF sintético no mesmo formato, ou ficam no `estructo-baselines`.
- `assets/protensao/prancha-a1.dxf` e `ancoragens.dxf` são o modelo de prancha e os blocos do escritório. Tratar como `LAYERST.DAT`: só com liberação.
- As referências visuais `docs/protensao/referencias/*.png` (pranchas e telas) seguem a mesma regra.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| `flexao`, `cortante`, `torcao`, `els`, `detalhamento` | **Reaproveitar** como motor de seção de viga (G06) | Namespace próprio. Oráculos do Bastos já existem: trazer os testes junto. Revisar os itens no perfil 2023 + emenda (E.4) e no perfil 2014 para comparar com o TQS |
| `esforcos.py` | **Só referência ou teste cruzado** | Viga contínua com EI constante: **não promover a pórtico** (PLANEJAMENTO 9). Serve de oráculo de viga contínua para o solver do G04 |
| `armacao.py`, `montagem3d.py`, `detalhe_tqs.py` | **Adaptar** para o editor de armaduras (G11) | Medem por fora com arredondamento: separar comprimento geométrico, cotado e de fabricação (11.2). A montagem 3D e a colisão são ponto de partida do G03A |
| `furos.py` | **Reaproveitar** (G06) | Pequeno, com teste |
| `protensao_calculo`, `protensao_passiva` | **Adaptar** para o G13 | Escopo: vigas com **monocordoalha engraxada, pós-tração sem aderência**. Não cobre a aderente. As hipóteses abertas estão na lista da `DIMENSIONAMENTO.md` ("Hipóteses a confirmar"): levar para o `DUVIDAS.md` do Estructo antes do G13 |
| `protensao_tqs` | **Adaptar** para o extrator do TQS (E.9, G04T) | Leitura de DXF do TQS é permitida (formato textual). Os testes precisam de DXF sintético |
| `protensao_detalhe`, `protensao_dxf`, `protensao_editor`, `protensao_prancha`, `protensao_3d`, `protensao_ifc` | **Referência** para o desenho e o IFC da protensão (G11, G13, G03) | O motor vetorial e o perfil IFC do Estructo são decididos por ADR. A lógica de abertura dos cabos e de ancoragens vale como especificação |
| `dxf.py`, `desenho.py`, `vista3d.py`, `memorial.py` | **Referência** | DXF R12 escrito à mão e SVG. O Estructo terá cena vetorial comum. O memorial serve de modelo de conteúdo (cada expressão com o item da norma) |
| `projeto.py` | **Referência** | O padrão de validação campo a campo com aviso vale para a migração de formato (G01) |
| `app.py`, `interface/`, `estilo_*`, `acesso_*` | **Não entra** | Streamlit (PLANEJAMENTO 9: nenhuma tela entra sem reescrita) e controle de acesso do site |
