# Inventário: FundaCalc e BlocoCalc

**08/11/2026 • Item E.1e do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/fundacalc` (GitHub), ramo `main` |
| Commit conferido | `3652c66` (05/11/2026), 55 commits |
| Versão | FundaCalc 1.0.1 |
| Pilha | Streamlit 1.64, numpy, scipy, ifcopenshell, matplotlib, openpyxl, Python 3.13 |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\FundaCalc`: **não comparada** (este inventário leu o GitHub; a pasta do PC pode ser lida só para leitura, como no BlocoCalc) |
| BlocoCalc | Repositório próprio (`BlocoCalc` no GitHub), fora da lista desta sessão. Inventariado na pasta do PC em [BlocoCalc.md](BlocoCalc.md). Não há cópia dele no FundaCalc: `fundacalc/blocos/` continua o Nokkentved |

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
| `blocos/` (`nokkentved.py`, `arranjos.py`, `lote.py`, `memorial.py`) | 600, 220, 170, 1078 | **O Nokkentved incorporado** (seção 6) | reportlab | `test_blocos` (16) |
| `ferramentas/importar_apps.py` | 158 | Copia os outros apps para `apps/<nome>/` e troca os imports por `from apps.<nome> import ...` | — | `test_importar_apps` |
| `app.py`, `app_fundacalc.py`, `interface/*`, `estilo_*`, `acesso_*` | ~5 mil | Telas Streamlit, menu da família e conta do site | streamlit | `test_app`, `test_apps`, `test_lateral` |

O que `calculo.py` cobre:
- métodos de Aoki-Velloso, Décourt-Quaresma e Teixeira;
- verificações da NBR 6122 (8.2.1.2: Rp ≤ Rl) e da NBR 6118;
- efeito de grupo: Converse-Labarre e ruptura em bloco de Terzaghi & Peck;
- tração;
- sete tipos de estaca.

## 3. Unidades e sinais

- **Cálculo:** m, kN e kPa, como no núcleo do Estructo. A seção da estaca entra em cm e a armadura em cm².
- **Perfil SPT:** o N medido em zᵢ representa o trecho (zᵢ₋₁, zᵢ], com z₀ = 0. O solo do trecho é o da camada que contém o ponto médio.
- **Cargas no topo da estaca** (características):
  - z para cima e Fz positiva é compressão.
  - Mx e My seguem a mão direita: Fx acima do topo gera My positivo e Fy gera Mx negativo.
  - É a mesma regra do SapataCalc.
  - **A tela recebe em tf?** Conferir na interface antes de trazer, com o D-17 em mente.
- **Norma:** cita "NBR 6118:2026" e NBR 6122:2022. No Estructo vale a 6118:2023 com a Emenda 1 de 2026.

## 4. Testes rodados

**Resultado:** 349 testes passaram e 20 foram pulados, em 88 s. Os 20 pulados são de `test_sondagem_pdf.py` e `test_sondagens.py` e não acham os laudos ("TESTE-LAUDO-xx.pdf ausente"), porque a pasta `LAUDOS-TESTE/` não está no repositório. Nenhum falhou. Ambiente: Python 3.13.18, Linux, pytest 9.2.0, com as versões do `requirements.txt`. Comando: `python -m pytest -q`.

O exemplo de `test_calculo.py` foi conferido à mão no próprio teste: Aoki-Velloso e Décourt-Quaresma passo a passo, com Padm = 204,06 kN.

- **Faltam exemplos de livro** para Teixeira, Converse-Labarre e Aoki & Lopes. Antes do G08, trazer exemplos do Cintra & Aoki ("Fundações por estacas") ou do Velloso & Lopes, com edição e página.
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
| `blocos/` | `Nokkentved` `0afbdb7` | **Diverge, e a cópia do FundaCalc é a mais nova** (01/11 contra 25/10). Diferenças abaixo |

Diferenças entre `blocos/` e o repositório Nokkentved:
- `FATOR_ADM_VENTO` = **1,15** (valor do código, a conferir na NBR 6122:2022 com o item antes de entrar no Estructo) contra 1,0 no Nokkentved.
- `arranjos.py` desenha o contorno do bloco pela envoltória convexa (`_envoltoria`) no lugar do retângulo (`limites_bloco`).
- O próprio script diz: "o Nokkentved passou a fazer parte do FundaCalc, em `blocos/`".

**Fonte para trazer código:**
- `blocos/` para o método de Nokkentved;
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
| `calculo.py` (capacidade de carga) | **Reaproveitar** nas fundações profundas (G08) | Já em kN, m e kPa. Precisa de oráculo de livro para Teixeira e para o efeito de grupo. O PLANEJAMENTO 9 lembra que ele não forma sozinho um laço solo-estrutura |
| `analise.py` (Winkler, Aoki & Lopes) | **Adaptar** (G08) | A viga sobre molas é ponto de contato com o solver do G04 (molas do SISEs, interação solo-estrutura). Oráculo de livro para o recalque |
| `armadura.py`, `dxf_armadura.py` | **Adaptar** para o dimensionamento e o desenho de estacas (G08, G11) | Flexão oblíqua do topo: conferir contra o motor de flexão composta de pilares do Estructo para não ter dois |
| `sondagem_pdf.py` | **Reaproveitar** (G08), unificado com o porte do SapataCalc | Testes com laudos sintéticos. Os reais ficam fora |
| `blocos/` (Nokkentved) | **Reaproveitar** (G08) | Ver o inventário do Nokkentved. A fonte é esta cópia |
| `auditoria.py` | **Referência forte** | Mesmo padrão do SapataCalc. Remover o BOM ao trazer |
| `parametros.py`, `memorial.py`, `docs/PADRAO-MEMORIAL-PDF.md` | **Referência** | O padrão editorial da memória vale para o memorial do Estructo (G12) |
| `ferramentas/importar_apps.py`, `apps/` | **Não entra** | Mecanismo de publicação no site. As fontes são os repositórios de cada app |
| `app*.py`, `interface/`, `estilo_*`, `acesso_*` | **Não entra** | Streamlit e site |
