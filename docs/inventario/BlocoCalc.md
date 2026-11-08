# Inventário: BlocoCalc (blocos sobre estacas)

**08/11/2026 • Item E.1e do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/BlocoCalc` (GitHub), ramo `main`. **Não está na lista de repositórios desta sessão**: a leitura foi feita na pasta do PC |
| Pasta conferida | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\BlocoCalc`, só leitura |
| Commit conferido | `14e8441` (`refs/heads/main` da pasta, atualizado por `git pull` em 01/11/2026). Não foi possível conferir se há alteração local sem commit |
| Pilha | Python 3.11 ou mais novo (rodado em 3.13), PySide6, Pydantic 2, numpy e scipy. Opcionais: gmsh, CalculiX (externo), PyVista e pyvistaqt |
| `BlocoCalc_v1.0.1` | **Não é outra versão do código.** Tem só o `PLANO.md` inicial (um rascunho do CLAUDE.md, com a arquitetura em `packages/` que não foi seguida) e as pastas `NORMAS` e `REFERENCIAS-BIBLIOGRAFIA` em PDF. Nada dela entra (PLANEJAMENTO 9) |

Tamanho: 40 arquivos `.py` em `src/`, 7,3 mil linhas, e 320 funções de teste. Tem 14 ADRs próprios em `docs/adr/` e o `docs/02-metodos.md` com as decisões D1 a D20, todas datadas e aprovadas pelo Eng. Rodrigo.

É o projeto da família mais próximo da arquitetura do Estructo: aplicativo desktop com PySide6, pacote de cálculo sem Qt (verificado em `tests/unit/test_architecture.py`), contratos imutáveis e ADRs.

## 2. Módulos

| Módulo | Linhas | O que faz | Depende de | Qt | Testes |
|---|---|---|---|---|---|
| `schemas.py` | 400 | Contratos Pydantic imutáveis (`frozen`, `extra="forbid"`) de entrada, resultado e projeto. `SCHEMA_VERSION = "8"`, lê v1 a v8 | `pydantic` | não | `test_schemas` |
| `analysis.py` | 1091 | Monta a análise completa. É a única ponte entre `core` e `standards`, com trilha de auditoria (`AuditTrail`) | `core`, `standards`, `geometry` | não | `test_analysis` |
| `core/reactions.py` | 124 | M1: reações de bloco rígido por equilíbrio, R = a + b·x + c·y | `schemas` | não | `test_reactions` |
| `core/strut_tie.py` | 660 | M5 Santos/Stucchi: bielas e tirantes para 2 a N estacas (grade, fora de grade, fileiras desencontradas; D13, D15, D17) | `numpy`, `scipy` | não | `test_strut_tie*` (4) |
| `core/space_truss.py`, `cap_truss.py` | 158, 137 | M7: treliça 3D ótima por programação linear (mínimo de Σ F·l), para confrontar o pilar fictício (D12) | `numpy`, `scipy` | não | `test_space_truss`, `test_cap_truss` |
| `core/flexible_cap.py` | 187 | Bloco flexível: momentos nas seções S1 do CEB-70, cortante e carga de punção (D9) | `schemas` | não | `test_flexible_cap` |
| `standards/*` | 9 módulos, ~900 | Verificações da NBR 6118: ancoragem, barras, detalhamento, durabilidade, flexão, rigidez do bloco (22.7.1), cortante de laje, resistências, nós e bielas | `schemas` | não | um teste por módulo |
| `geometry/` | 234 | Pilar fictício (M8, D10) e posição das barras | `schemas` | não | 2 |
| `fem/ccx.py`, `mesh.py`, `loads.py`, `post.py` | 173, 105, 74, 124 | MEF linear sob demanda (D14, D16): malha pelo gmsh, arquivo `.inp`, CalculiX como **processo externo** (parâmetro, `BLOCOCALC_CCX` ou PATH), leitura do `.frd`, molas nas estacas | `numpy`, `gmsh` | não | `test_fem_*` (4) |
| `report/memorial.py`, `drawings.py`, `dxf.py` | 409, 511, 235 | Memorial em HTML, desenhos SVG e DXF escrito à mão (sem `ezdxf`) | — | não | 3 |
| `persistence/project.py` | 56 | Arquivo de projeto `.bloco` (JSON do contrato, ADR-004) | `pydantic` | não | `test_project_file` |
| `viz/scene.py` | 462 | Cena 3D em malhas PyVista, sem Qt (ADR-006) | `pyvista` | não | `test_scene` |
| `app/main_window.py`, `view3d.py` | 882, 343 | Tela PySide6 e vista 3D por pyvistaqt | `PySide6`, `pyvistaqt` | **sim** | `test_main_window` |

## 3. Unidades e sinais

- **Unidades internas:** N, mm e MPa, em todo o pacote. Nos benchmarks, 1 tf = 9 806,65 N. É o mesmo fator do Estructo (ver D-17).
- **Sinais (`core/reactions.py`):** compressão positiva. `my` comprime o lado +x e `mx` comprime o lado +y. **Não é a convenção do Nokkentved**, em que Mx positivo comprime o lado −y (`Convencao.mx = −1`). Quando os dois motores convergirem no G08, a conversão precisa de teste.
- Forças horizontais entram como momento, com braço igual à distância do topo do bloco ao plano das cabeças das estacas. A força horizontal em si não é distribuída às estacas.
- As cargas já chegam de cálculo (com γf). O γn = 1,2 (D3) é aplicado nas verificações, não nas reações.
- Peso próprio = 5 % da normal de cálculo de cada caso (D7, NBR 6122:2019, 5.6). É uma simplificação a favor da segurança, aprovada para o BlocoCalc. No Estructo o peso próprio vem do modelo.
- **Normas:** NBR 6118:2023 (versão corrigida 2), NBR 6122:2019 com a Emenda 1:2022 e NBR 8681:2025. No Estructo vale a 2023 com a Emenda 1 de 2026: conferir os itens de 22 (blocos) no delta do E.4.
- **Versão dos contratos:** a docstring de `schemas.py` ainda fala em "schemas v5", mas a constante é 8. O PLANEJAMENTO 9 já registra a reconciliação.

## 4. Testes rodados

**Resultado:** 353 testes passaram e 7 foram pulados, em 11 s. Os 7 pulados precisam do CalculiX (`ccx`), que não está instalado aqui. Ambiente: Python 3.13.18, Linux, pytest 9.1.1, Pydantic 2.14, PySide6 6.12 (offscreen), PyVista 0.49 e gmsh 4.15 (precisou da `libGLU`). Comando: `python -m pytest -q`, com `src` no caminho.

Oráculos independentes que já existem (seção 5 do `02-metodos.md`):

| Benchmark | Fonte | Valida |
|---|---|---|
| B1 | Macedo (2022), §6.1, Tab. 6.1 | M3 a M6 no mesmo bloco de 4 estacas |
| B2 | Planilha "Bloco sobre N estacas" | M5 para N estacas (4×2) |
| B4 | CRSI Design Guide, cap. 8 | M1, reações com momentos e estaqueamento assimétrico |
| B5 | Gomes (2015), §5.1 | M7 e MEF |
| B6 | Macedo (2022), §6.2 | Pilar fictício contra a treliça 3D |
| B7 | Bavaresco (2016), §3.1 e §5 | M5 fora de grade, regra dos 4/5 |

Os valores são recalculados e conferidos contra a fonte, e os erros encontrados nas publicações estão registrados (B1). É o oráculo de livro para 3 ou mais estacas que falta ao Nokkentved: o B4 do CRSI cobre o M1, que é o mesmo método de reações.

## 5. Dependências e licenças

| Pacote | Licença | Uso comercial fechado | Onde |
|---|---|---|---|
| pydantic | MIT | Sim | contratos |
| numpy, scipy | BSD-3 | Sim | motor |
| PySide6-Essentials | LGPL-3.0 | Sim, com ligação dinâmica (já é a pilha do Estructo) | telas |
| pyvista, pyvistaqt (VTK) | MIT (VTK: BSD-3) | Sim | vista 3D |
| gmsh | **GPL-2.0 ou mais nova**, com exceções só para bibliotecas nomeadas (Netgen, OpenCASCADE e outras) | **Não**, se for carregado no mesmo processo (o módulo Python carrega a `libgmsh`). Há licença comercial dos autores | malha do MEF |
| CalculiX (`ccx`) | **GPL-2.0** (os cabeçalhos citam só a versão 2; conferir na versão escolhida) | Só como programa separado, sem distribuição conjunta, a confirmar por ADR (PLANEJAMENTO 9, v0.9) | MEF |
| hypothesis | MPL-2.0 | Só no desenvolvimento | testes |

**O gmsh é o ponto novo:** com a licença comercial do Estructo, o adapter de malha não pode vir como está. As saídas são a licença comercial do gmsh, rodar o gmsh como processo externo (como o `ccx`) ou outro gerador de malha. Fica para o ADR do solver (G04).

## 6. Cópias divergentes

- Não há cópia do BlocoCalc no FundaCalc. O `fundacalc/blocos/` é a continuação do Nokkentved (reações e arranjos), não do BlocoCalc.
- Os dois projetos calculam reações de bloco rígido com a mesma hipótese (R linear em planta), com convenções de sinais diferentes (seção 3).
- `BlocoCalc_v1.0.1` não tem código (seção 1).

## 7. Segredos e o que não entra no Estructo

- Varredura de `src/`: não há chave, senha, token, URL privada nem `acesso_estructocalc.py`. O único endereço é o namespace do SVG.
- Não há saída do TQS nem projeto de cliente: os testes montam os blocos em `tests/factories.py`.
- O `.gitignore` bloqueia `*.pdf` (normas licenciadas). As normas e a bibliografia ficam só na pasta `BlocoCalc_v1.0.1` do PC e **não entram**.
- A planilha "Bloco sobre N estacas" (B2) é material de terceiros: o teste usa só os dados de entrada e os valores recalculados.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| `core/strut_tie.py`, `space_truss.py`, `cap_truss.py`, `flexible_cap.py`, `standards/*` | **Reaproveitar** como motor de blocos (G08) | Trazer com os benchmarks B1 a B7 e o `02-metodos.md`, que vira fonte do `DUVIDAS.md` (D4 e D5 ainda são padrões provisórios). Conferir a NBR 6118 com a emenda de 2026. Converter na borda (ADR-0001) |
| `core/reactions.py` | **Reaproveitar** junto com o Nokkentved (G08) | Um só motor de reações de bloco rígido. Unificar a convenção de sinais com teste |
| `schemas.py`, `persistence/` | **Referência** de padrão | Contrato imutável com versão e migração para o formato de projeto do Estructo (G01). Reconciliar a docstring da versão |
| `fem/ccx.py`, `loads.py`, `post.py` | **Referência** do adapter de solver externo (G04) | É o padrão que o PLANEJAMENTO 9 aponta: executável por parâmetro, variável de ambiente ou PATH, arquivo temporário, leitura do resultado. CalculiX só como programa separado (ADR) |
| `fem/mesh.py` | **Não entra como está** | Usa o gmsh no mesmo processo (GPL). Decidir no ADR do G04 |
| `viz/scene.py`, `report/*` | **Referência** | Cena 3D, desenho e memorial do Estructo são próprios (G02, G11). O DXF escrito à mão não serve: o Estructo usa `ezdxf` |
| `analysis.py` (`AuditTrail`) | **Referência** | A trilha de auditoria por análise cabe na auditoria do edifício |
| `app/` | **Não entra** | A tela do Estructo é própria (Conceito A) |
