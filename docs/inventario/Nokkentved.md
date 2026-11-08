# Inventário: Nokkentved (reações em estacas)

**08/11/2026 • Item E.1c do ROADMAP • leitura do código, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | `rodrigobispoeng-a11y/Nokkentved` (GitHub), ramo `main` |
| Commit conferido | `0afbdb7` (25/10/2026), 20 commits |
| Pilha | Streamlit 1.64 e Python 3.13. Executável Windows por PyInstaller (`ReacaoEstacas.spec`, `gerar_exe.ps1`) e Docker para o Render (`Dockerfile`) |
| Cópia no PC | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\Nokkentved`: **não comparada** (este inventário leu o GitHub; a pasta do PC pode ser lida só para leitura, como no BlocoCalc) |
| Cópia no FundaCalc | `fundacalc/blocos/` (01/11/2026). **É a versão mais nova**: o Nokkentved "passou a fazer parte do FundaCalc" (`ferramentas/importar_apps.py`). Ver a seção 6 |

Tamanho: 11 arquivos `.py`. O motor tem 600 linhas.

## 2. Módulos

| Módulo | Linhas | O que faz | Depende de | Streamlit | Testes |
|---|---|---|---|---|---|
| `nokkentved.py` | 600 | Faz quatro coisas, listadas abaixo. Tem linha de comando própria (`--esforcos`, `--blocos`) | — | não | `test_nokkentved` (11) |
| `arranjos.py` | 143 | Catálogo de arranjos de 1 a 24 estacas com e = 2,5·Ø (filas, defasadas, quincôncio) e rotação | — | não | 1 |
| `lote.py` | 165 | Configuração dos blocos (modelo, Ø, estacas) e verificação em lote; ordem e prefixos | `arranjos`, `nokkentved` | não | 1 |
| `memorial.py` | 904 | Memorial em PDF (padrão do FundaCalc) | `reportlab` | não | 1 |
| `app.py`, `iniciar.py`, `acesso_estructocalc.py` | 1261, 29, 148 | Telas, entrada do executável e conta do site | `streamlit`, `altair`, `pandas` | **sim** | `test_app` (11) |

O que `nokkentved.py` faz:

1. Lê o arquivo de esforços do TQS (`PORLID.TXT` ou `ESFORCOS-ATUANTES.TXT`, separado por tabulação), com qualquer número de casos.
2. Calcula as reações pelo método de Nokkentved: bloco rígido, estacas verticais iguais e articuladas, R_i = N/n + b·u_i + c·v_i, com a forma geral para Σuv ≠ 0.
3. Trata blocos de 1 e 2 estacas e pede travamento com o momento que sobra.
4. Faz as combinações por soma direta e confere a carga admissível com a majoração para vento.

## 3. Unidades e sinais

- **Unidades:** tf, tf·m e m, iguais ao arquivo do TQS. Não há conversão para kN dentro do motor.
- **Convenção (`class Convencao`):** os esforços chegam **como o TQS exporta**, sem conversão (`Esforcos`). A troca para a convenção interna é feita por fatores:
  - `fz = +1`: Fz positivo é compressão.
  - `mx = −1`: Mx positivo comprime o lado −y (mão direita).
  - `my = +1`: My positivo comprime o lado +x.
- **Momentos no CG do estaqueamento:**
  - Mu = my·My − N·xc + Fx·h
  - Mv = mx·Mx − N·yc + Fy·h
  - N = Fz + peso próprio. h é a altura para transferir Fx e Fy à cota das cabeças das estacas.
- **Simultaneidade:** cada caso do arquivo traz Fz, Fx, Fy, Mx e My juntos. As combinações somam o Caso 1 com **cada** caso inteiro, sem misturar componentes de casos diferentes. A simultaneidade do TQS é preservada, como pede o PLANEJAMENTO 9.
- **Combinações:** soma direta (Caso 1, Caso 1 + vento, desaprumo, empuxo...). **Não são as combinações da NBR 8681**: é a verificação por carga admissível de estaca, com a majoração da admissível nas combinações com vento. No Estructo isso precisa ficar declarado como critério geotécnico (NBR 6122), separado do ELU estrutural.

## 4. Testes rodados

**Resultado:** 30 testes passaram, em 7 s (as funções têm parâmetros). Nenhum falhou ou foi pulado. Ambiente: Python 3.13.18, Linux, pytest 9.2.0, com as versões do `requirements.txt`. Comando: `python -m pytest -q`.

**Lacuna de oráculo:** os testes conferem leitura, nomenclatura, blocos de 1 e 2 estacas (contas à mão no próprio teste) e a soma das reações. **Não há exemplo resolvido de livro** do método de Nokkentved para blocos de 3 ou mais estacas com momento nas duas direções. Antes de usar o motor no Estructo, o teste precisa de um oráculo independente, com autor, edição e página. O BlocoCalc já tem um para o mesmo método de reações: o B4 (CRSI Design Guide, cap. 8; ver `BlocoCalc.md`, seção 4). Alternativas: Alonso ("Exercícios de fundações") ou Velloso e Lopes.

## 5. Dependências e licenças

| Pacote | Versão | Licença | Uso comercial fechado | Onde |
|---|---|---|---|---|
| streamlit | 1.64.0 | Apache-2.0 | Sim, mas não entra | telas |
| pandas | 3.0.6 | BSD-3 | Sim | telas |
| altair | 6.3.0 | BSD-3 | Sim | gráfico das taxas |
| reportlab | 5.0.1 | BSD | Sim | memorial |
| itsdangerous | 2.2.0 | BSD-3 | Sim, mas não entra | conta do site |
| PyInstaller (só no `.spec`) | — | GPL-2.0 com exceção de bootloader | Sim, para empacotar aplicação proprietária (a exceção permite) | executável |

O motor (`nokkentved.py` e `arranjos.py`) só usa a biblioteca padrão.

## 6. Cópias divergentes

`fundacalc/blocos/` é a continuação deste repositório dentro do FundaCalc. Diferenças:

- `FATOR_ADM_VENTO` = **1,15** em `blocos/`, majoração de 15 % da carga admissível com vento (valor do código, a conferir na NBR 6122:2022 com o item). Neste repositório é 1,0, sem majoração.
- `arranjos.py` de `blocos/` desenha o contorno do bloco pela envoltória convexa das estacas (`_envoltoria`) no lugar do retângulo (`limites_bloco`).
- `blocos/memorial.py` tem 1078 linhas, contra 904 aqui.

**Fonte para trazer código: `fundacalc/blocos/`**, com os testes deste repositório e os de `fundacalc/tests/test_blocos.py`.

`acesso_estructocalc.py` difere das cópias dos outros apps. É o controle de acesso do site e não entra.

## 7. Segredos e o que não entra no Estructo

- `acesso_estructocalc.py` lê as variáveis do site (`SEGREDO_SESSAO`, `SUPABASE_*`, `URL_SITE`). Só liga com `ESTRUCTOCALC=1`, definida no `Dockerfile`. Não há valor gravado. **Não entra.**
- `PUBLICACAO.md` descreve o domínio do site e o fluxo do cookie, sem credenciais. Não entra (é do site).
- Não há saída do TQS no repositório: o arquivo de esforços dos testes é **sintético** (`tests/exemplo.py`). É o padrão que o Estructo deve seguir.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| (fonte) | — | Usar `fundacalc/blocos/`, a versão mais nova (seção 6) |
| Leitura do `ESFORCOS-ATUANTES.TXT` (`ler_esforcos_texto`, `mapa_colunas`, `caso_do_titulo`) | **Reaproveitar** no extrator do TQS (E.9) | Formato textual. Preservar a convenção `Convencao` e a simultaneidade por caso. Os testes já usam arquivo sintético |
| Método de Nokkentved (`calcular_bloco`, travamentos) | **Reaproveitar** nas fundações em estacas (G08), com a fonte geotécnica do FundaCalc | Precisa de oráculo de livro para 3 ou mais estacas (seção 4). Converter para kN na borda (ADR-0001). Declarar o critério de combinação por carga admissível |
| `arranjos.py` | **Reaproveitar** (G08) | Catálogo de arranjos padrão com e = 2,5·Ø. Conferir contra os arranjos dos blocos do FundaCalc/BlocoCalc para não ter dois catálogos |
| `lote.py`, `memorial.py` | **Referência** | O lote é ideia de tela. O memorial serve de modelo de conteúdo |
| `app.py`, `iniciar.py`, `acesso_*`, `Dockerfile`, `.spec` | **Não entra** | Streamlit, publicação no site e empacotamento |
