# Inventário: FundaCalc

**08/11/2026 • Item E.1e do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/fundacalc` (GitHub), ramo `main` |
| Commit conferido | `3652c66` (05/11/2026), 55 commits |
| Versão | FundaCalc 1.0.1 |
| Pilha | Streamlit 1.64, numpy, scipy, ifcopenshell, matplotlib, openpyxl, Python 3.13 |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\FundaCalc`: **não comparada** (este inventário leu o GitHub) |

O FundaCalc tem dois papéis:
1. **App próprio:** capacidade de carga de estacas, armadura e desenho.
2. **Hub da família no site:** roda os outros apps no mesmo serviço, a partir de cópias em `apps/`.

Tamanho do app próprio: cerca de 9 mil linhas na raiz e em `blocos/`, com 261 funções de teste.

## 2. Módulos do app próprio

| Módulo | Linhas | O que faz | Externo | Testes |
|---|---|---|---|---|
| `calculo.py` | 1276 | Capacidade de carga de estaca isolada pelo SPT. Detalhes abaixo da tabela | — | `test_calculo` (exemplo conferido à mão no próprio teste) |
| `analise.py` | 630 | Estaca sob carga transversal (Winkler, viga com molas nos nós do SPT) e recalque (Aoki & Lopes, 1975) | numpy | `test_analise` |
| `armadura.py` | 595 | Armadura de estaca moldada in loco: NBR 6122:2022, Tabela 4, e NBR 6118, com flexo-compressão ou flexo-tração oblíqua no topo | — | 5 |
| `parametros.py` | 429 | Tabelas dos métodos e da NBR 6122 (`Parametros`), editáveis e gravadas no projeto | — | 12 |
| `auditoria.py` | — | Conferências por outro caminho: R = Rp + Rl, Padm ≤ R/FS e mínimo entre geotécnica e estrutural. **Começa com BOM UTF-8** (U+FEFF), o que quebra `ast.parse` sem `utf-8-sig` | — | `test_auditoria` |
| `sondagem_pdf.py` | 1144 | Lê laudos SPT em PDF de qualquer empresa pela posição das palavras (colunas, régua de profundidade, NSPT, camadas e N.A.) | pdfplumber | `test_sondagem_pdf`, `test_sondagens` |
| `dxf_armadura.py`, `desenho_pdf.py` | 687, 210 | Prancha da armadura da estaca: elevação, seção, dobramento e tabela de aço | ezdxf, reportlab | 1, 1 |
| `memorial.py`, `exemplos.py` | 1647, 67 | Memorial em PDF (o padrão `PADRAO-MEMORIAL-PDF.md` da família nasce aqui) | reportlab | 5, 1 |
| `blocos/` (`nokkentved.py`, `arranjos.py`, `lote.py`, `memorial.py`) | 600, 220, 170, 1078 | Reações em blocos de estacas pelo método de Nokkentved (detalhes abaixo) | reportlab | `test_blocos` (16) |
| `ferramentas/importar_apps.py` | 158 | Copia os outros apps para `apps/<nome>/` e troca os imports por `from apps.<nome> import ...` | — | `test_importar_apps` |
| `app.py`, `app_fundacalc.py`, `interface/*`, `estilo_*`, `acesso_*` | ~5 mil | Telas Streamlit, menu da família e conta do site | streamlit | `test_app`, `test_apps`, `test_lateral` |

O que `calculo.py` cobre:
- métodos de Aoki-Velloso, Décourt-Quaresma e Teixeira;
- verificações da NBR 6122 (8.2.1.2: Rp ≤ Rl) e da NBR 6118;
- efeito de grupo: Converse-Labarre e ruptura em bloco de Terzaghi & Peck;
- tração;
- sete tipos de estaca.

O que `blocos/` cobre (é o antigo app Nokkentved, que passou a fazer parte do FundaCalc; o repositório `Nokkentved` separado não é mais fonte, por decisão do Eng. Rodrigo em 08/11/2026):
- leitura do arquivo de esforços do TQS (`PORLID.TXT` ou `ESFORCOS-ATUANTES.TXT`, separado por tabulação), com qualquer número de casos (`ler_esforcos_texto`, `mapa_colunas`, `caso_do_titulo`);
- reações pelo método de Nokkentved: bloco rígido, estacas verticais iguais e articuladas, R_i = N/n + b·u_i + c·v_i, com a forma geral para Σuv ≠ 0;
- blocos de 1 e 2 estacas, com pedido de travamento para o momento que sobra;
- combinações por soma direta e conferência da carga admissível, com `FATOR_ADM_VENTO` = 1,15 nas combinações com vento;
- catálogo de arranjos de 1 a 24 estacas com e = 2,5·Ø (`arranjos.py`), com o contorno do bloco pela envoltória convexa;
- verificação em lote (`lote.py`) e memorial em PDF.

## 3. Unidades e sinais

- **Cálculo:** m, kN e kPa, como no núcleo do Estructo. A seção da estaca entra em cm e a armadura em cm².
- **Perfil SPT:** o N medido em zᵢ representa o trecho (zᵢ₋₁, zᵢ], com z₀ = 0. O solo do trecho é o da camada que contém o ponto médio.
- **Cargas no topo da estaca** (características):
  - z para cima e Fz positiva é compressão.
  - Mx e My seguem a mão direita: Fx acima do topo gera My positivo e Fy gera Mx negativo.
  - É a mesma regra do SapataCalc.
  - **A tela recebe em tf?** Conferir na interface antes de trazer, com o D-17 em mente.
- **`blocos/` fica em tf, tf·m e m**, como o arquivo do TQS, sem converter para kN (ver D-17).
- **Convenção do `blocos/` (`class Convencao`):** os esforços chegam como o TQS exporta e a troca é feita por fatores: `fz = +1` (Fz positivo é compressão), `mx = −1` (Mx positivo comprime o lado −y) e `my = +1` (My positivo comprime o lado +x). No CG do estaqueamento: Mu = my·My − N·xc + Fx·h e Mv = mx·Mx − N·yc + Fy·h, com N = Fz + peso próprio e h a altura de transferência de Fx e Fy às cabeças das estacas.
- **Simultaneidade:** as combinações somam o Caso 1 com cada caso inteiro do arquivo, sem misturar componentes de casos diferentes, como pede o PLANEJAMENTO 9.
- **Combinações do `blocos/`:** são soma direta para a verificação por carga admissível (NBR 6122), não as combinações da NBR 8681. No Estructo isso fica declarado como critério geotécnico, separado do ELU.
- **Norma:** cita "NBR 6118:2026" e NBR 6122:2022. No Estructo vale a 6118:2023 com a Emenda 1 de 2026.

## 4. Testes rodados

**Resultado:** 349 testes passaram e 20 foram pulados, em 88 s. Os 20 pulados são de `test_sondagem_pdf.py` e `test_sondagens.py` e não acham os laudos ("TESTE-LAUDO-xx.pdf ausente"), porque a pasta `LAUDOS-TESTE/` não está no repositório. Nenhum falhou. Ambiente: Python 3.13.18, Linux, pytest 9.2.0, com as versões do `requirements.txt`. Comando: `python -m pytest -q`.

O exemplo de `test_calculo.py` foi conferido à mão no próprio teste: Aoki-Velloso e Décourt-Quaresma passo a passo, com Padm = 204,06 kN.

- **`blocos/`:** os testes conferem leitura, nomenclatura, blocos de 1 e 2 estacas (contas à mão) e a soma das reações. **Não há exemplo resolvido de livro** para blocos de 3 ou mais estacas com momento nas duas direções. O arquivo de esforços dos testes é sintético, que é o padrão a seguir.
- **Faltam exemplos de livro** para Teixeira, Converse-Labarre e Aoki & Lopes. Antes do G10, trazer exemplos do Cintra & Aoki ("Fundações por estacas") ou do Velloso & Lopes, com edição e página.
- A leitura de laudo depende da pasta `LAUDOS-TESTE/`, que **não está no repositório**. São laudos reais de empresas de sondagem, com gabaritos `.json`. Os testes que precisam dela ficam fora sem a pasta. **Os laudos são documentos de terceiros e de obras: não podem vir para o Estructo.**

## 5. Dependências e licenças

| Pacote | Versão | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra | telas |
| pandas, altair | 3.0.6, 6.3.0 | BSD-3 | Sim | telas |
| reportlab | 5.0.1 | BSD | Sim | memorial |
| ezdxf | 1.4.5 | MIT | Sim | DXF |
| pdfplumber | 0.11.10 | MIT | Sim | laudos |
| numpy, scipy | 2.2.4, 1.18.1 | BSD-3 | Sim | cálculo (e o SapCalc em `apps/`) |
| ifcopenshell | 0.9.0.post1 | LGPL-3.0 | Sim, com ligação dinâmica | MuroCalc e VigaCalc em `apps/` |
| matplotlib | 3.11.2 | PSF/BSD | Sim | VigaCalc em `apps/` |
| openpyxl | 3.1.5 | MIT | Sim | MuroCalc em `apps/` |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra | conta do site |

Não há dependência GPL ou AGPL.

## 6. Cópias divergentes (o ponto principal deste inventário)

O `ferramentas/importar_apps.py` gera as cópias em `apps/`, e o workflow `atualizar-apps.yml` roda o script quando um app muda (com o segredo `APPS_TOKEN`, que não está no código). Comparação arquivo a arquivo com os repositórios de origem, ignorando as linhas de import:

| Cópia | Origem | Resultado |
|---|---|---|
| `apps/calcpunc/` | `calcpunc` `e3e22f7` | 33 arquivos iguais. Faltam os 6 scripts de `referencia/reproducao/`, de propósito: o script não copia testes nem referências |
| `apps/sapcalc/` | `SapCalc` `f6ddaf0` | 49 arquivos iguais |
| `apps/calcvigas/` | `FNSvigas` `b46b3ca` | 32 arquivos iguais. Só o nome (VigaCalc no lugar de FNSvigas) muda em 3 docstrings |
| `apps/murocalc/` | `murocalc` | 152 arquivos iguais. Faltam 4 ferramentas de `tools/` |

O `blocos/` é o antigo Nokkentved, continuado dentro do FundaCalc (o próprio script diz: "o Nokkentved passou a fazer parte do FundaCalc, em `blocos/`"). O repositório `Nokkentved` separado ficou para trás e não é fonte. O `FATOR_ADM_VENTO` = 1,15 é valor do código: conferir na NBR 6122:2022, com o item, antes de entrar no Estructo.

**Fonte para trazer código:**
- `blocos/` para o método de Nokkentved, que só existe aqui;
- o repositório de cada app para o resto, porque as cópias de `apps/` são derivadas e não têm testes.

`estilo_estructocalc.py` é o mesmo em todas as cópias.

## 7. Segredos e o que não entra no Estructo

- `acesso_estructocalc.py` lê as variáveis do site (`SEGREDO_SESSAO`, `SUPABASE_*`, `URL_SITE`), sem valor gravado. **Não entra.**
- O workflow de atualização usa o segredo `APPS_TOKEN` do GitHub. O valor não está no código. **Não entra.**
- `LAUDOS-TESTE/` fica fora do repositório (seção 4). **Não entra.**
- `apps/calcvigas/assets/protensao/exemplo/` repete as **saídas do TQS** já apontadas no inventário do FNSvigas. **Não entra.**
- `DASHBOARD-FUNDCALC.png`, os manuais em PDF e o `Dockerfile` são da publicação no site. Não entram.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| `calculo.py` (capacidade de carga) | **Reaproveitar** nas fundações profundas (G10) | Já em kN, m e kPa. Precisa de oráculo de livro para Teixeira e para o efeito de grupo. O PLANEJAMENTO 9 lembra que ele não forma sozinho um laço solo-estrutura |
| `analise.py` (Winkler, Aoki & Lopes) | **Adaptar** (G10; interação solo-estrutura no G13) | A viga sobre molas é ponto de contato com o solver do G04 (molas do SISEs, interação solo-estrutura). Oráculo de livro para o recalque |
| `armadura.py`, `dxf_armadura.py` | **Adaptar** para o dimensionamento e o desenho de estacas (G10, G10A) | Flexão oblíqua do topo: conferir contra o motor de flexão composta de pilares do Estructo para não ter dois |
| `sondagem_pdf.py` | **Reaproveitar** (G10), unificado com o porte do SapataCalc | Testes com laudos sintéticos. Os reais ficam fora |
| `blocos/nokkentved.py`: leitura do `ESFORCOS-ATUANTES.TXT` | **Reaproveitar** no extrator do TQS (E.9, G04T) | Formato textual. Preservar a `Convencao` e a simultaneidade por caso |
| `blocos/nokkentved.py`: método e travamentos | **Reaproveitar** (G10) | Precisa de oráculo de livro para 3 ou mais estacas. Converter para kN na borda. Declarar o critério de carga admissível |
| `blocos/arranjos.py` | **Reaproveitar** (G10) | Um catálogo só de arranjos padrão |
| `blocos/lote.py`, `blocos/memorial.py` | **Referência** | Ideia de tela e modelo de memorial |
| `auditoria.py` | **Referência forte** | Mesmo padrão do SapataCalc. Remover o BOM ao trazer |
| `parametros.py`, `memorial.py`, `docs/PADRAO-MEMORIAL-PDF.md` | **Referência** | O padrão editorial da memória vale para o memorial do Estructo (G10) |
| `ferramentas/importar_apps.py`, `apps/` | **Não entra** | Mecanismo de publicação no site. As fontes são os repositórios de cada app |
| `app*.py`, `interface/`, `estilo_*`, `acesso_*` | **Não entra** | Streamlit e site |
