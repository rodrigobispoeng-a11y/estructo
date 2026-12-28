# Registro de licenças

O Estructo é software proprietário de uso comercial (decisão de 07/11/2026; antes, GPL-3.0). Toda dependência
entra nesta tabela antes de ir para `requirements.txt`. A coluna de compatibilidade agora é com distribuição
comercial fechada: permissivas (MIT, BSD, Apache) sim; LGPL sim com ligação dinâmica, aviso de licença e
possibilidade de o usuário trocar a biblioteca; GPL e AGPL não (no máximo como programa separado, a avaliar
por ADR com parecer jurídico).
"Em uso" = já está nos requirements; "Candidata" = citada no PLANEJAMENTO, entra só com ADR.
Licenças conferidas nas páginas oficiais dos projetos; confirmar de novo na versão fixada ao adotar.

| Pacote | Versão | Licença | Compatível com uso comercial | Estado | Uso |
|---|---|---|---|---|---|
| PySide6-Essentials (e shiboken6) | 6.12.0 | LGPL-3.0 (também GPL-2/3 ou comercial) | Sim (LGPL, ligação dinâmica) | Em uso | Interface (ADR-0002) |
| pytest | 9.2.0 | MIT | Sim | Em uso (só desenvolvimento) | Testes |
| pytest-qt | 4.5.0 | MIT | Sim | Em uso (só desenvolvimento) | Testes de tela |
| pytest-xdist (e execnet 2.1.2) | 3.8.0 | MIT | Sim | Em uso (só desenvolvimento) | Testes em paralelo no CI |
| PyNiteFEA | 3.2.1 | MIT | Sim | Em uso (só desenvolvimento) | Segundo cálculo do solver nos testes CT-03/CT-04 (ADR-0009) |
| matplotlib | 3.11.2 | Licença da Matplotlib (estilo PSF, permissiva); traz FreeType (FTL ou GPL-2, usada pela FTL) | Sim (só desenvolvimento, dependência do PyNite) | Em uso (só desenvolvimento) | Nenhum uso direto |
| prettytable | 3.18.0 | BSD-3-Clause | Sim | Em uso (só desenvolvimento, dependência do PyNite) | Nenhum uso direto |
| hypothesis | 6.170.18 | MPL-2.0 | Sim (só desenvolvimento; MPL é por arquivo e nada dele vai na distribuição) | Em uso (só desenvolvimento) | Testes de propriedade com semente fixa (VI.1, camada C6 do plano de validação independente) |
| sortedcontainers | 2.4.0 | Apache-2.0 | Sim | Em uso (só desenvolvimento, dependência do Hypothesis) | Nenhum uso direto |
| Dependências do matplotlib (só desenvolvimento) | contourpy 1.4.0, cycler 0.12.1, kiwisolver 1.5.1, packaging 26.3, python-dateutil 2.9.0.post0, six 1.17.0, wcwidth 0.9.4, pillow 12.3.0 | BSD-3, BSD, BSD, Apache-2.0 ou BSD-2, BSD ou Apache-2.0, MIT, MIT, MIT-CMU | Sim | Em uso (só desenvolvimento) | Nenhum uso direto; o Pillow também é usado em `tools/splash/` e `tools/digitalizacao_xi/` |
| numpy | 2.5.3 | BSD-3-Clause | Sim | `requirements.txt` (malhas do renderer, ADR-0005) | Cálculo, malhas do ensaio |
| scipy | 1.18.1 | BSD-3-Clause; a wheel `win_amd64` traz OpenBLAS (BSD-3), LAPACK (BSD-3-Open-MPI) e o runtime do GCC (GPL-3 com a GCC Runtime Library Exception 3.1); a de Linux traz ainda libquadmath (LGPL-2.1, ligação dinâmica) | Sim | `requirements.txt` (ADR-0009 aprovado em 12/11/2026) | Solver linear (G04): Cholesky em banda, SuperLU |
| ezdxf (com pyparsing, fonttools, typing_extensions) | 1.4.5 | MIT (pyparsing MIT, fonttools MIT, typing_extensions PSF) | Sim | `requirements.txt` (J.20b, 12/11/2026) | Importação de DXF dos detalhes típicos; depois DXF de saída |
| mcp (SDK oficial do Model Context Protocol, com mcp-types) | 2.3.0 | MIT | Sim | `requirements.txt` (ADR-0008 aceito em 12/11/2026; M.2a) | Servidor MCP do controle por IA (`estructo/mcp/`), importado só quando o servidor é ligado |
| Dependências do mcp | pydantic 2.14.3, pydantic_core 2.50.4, anyio 4.16.0, jsonschema 4.26.0 (com jsonschema-specifications, referencing 0.37.0, rpds-py, attrs 26.1.0), PyJWT 2.15.1, h11 0.16.0, annotated-types, typing-inspection, truststore 0.10.5; httpx2, httpcore2, starlette 1.10.0, sse-starlette, uvicorn 0.54.0, idna 3.20, click 8.5.1; cffi 2.1.1, pycparser 3.12; opentelemetry-api, python-multipart 0.0.33; cryptography 50.0.2; typing_extensions, pywin32 (só Windows) | MIT; BSD-3-Clause; MIT-0 (cffi); Apache-2.0 (opentelemetry-api, python-multipart: o aviso NOTICE de cada um vai junto do instalador); Apache-2.0 ou BSD-3-Clause (cryptography); PSF-2.0 | Sim (nenhuma GPL, AGPL ou LGPL; conferido no ADR-0008) | `requirements.txt` (vêm com o mcp) | uvicorn usado direto pelo servidor HTTP local (`estructo/mcp/http_local.py`, M.2b1); as demais sem uso direto |
| ifcopenshell | 0.9.0.post1 | LGPL-3.0 (o núcleo C++ traz Open CASCADE, LGPL-2.1 com exceção) | Sim (LGPL, ligação dinâmica: módulo importado em tempo de execução, trocável pelo usuário; aviso de licença no instalador) | `requirements.txt` (ADR-0014, Eng. Rodrigo 28/11/2026) | Leitura dos IFC das outras disciplinas na vista 3D da compatibilização (`estructo/bim/leitura_ifc.py`); a exportação IFC (perfil, G03) segue em ADR próprio |
| mitsuba | 3.9.1 | BSD-3-Clause (Mitsuba 3, EPFL) | Sim | `requirements.txt` (Eng. Rodrigo 30/11/2026, cartão «Só o ray tracing») | Ray tracing das vistas 3D (`estructo/render/raytracing.py`) |
| drjit | 1.5.0 | BSD-3-Clause | Sim | `requirements.txt` (vem com o mitsuba) | Nenhum uso direto; a variante LLVM carrega a biblioteca do LLVM da máquina, se houver (Apache-2.0 com exceção LLVM, ligação dinâmica) |
| Dependências do ifcopenshell | shapely 2.2.0, lark 1.3.1, isodate 0.7.2 (numpy, pyparsing, python-dateutil, typing_extensions já registradas) | BSD-3-Clause (shapely; traz GEOS, LGPL-2.1, ligação dinâmica); MIT (lark); BSD-3-Clause (isodate) | Sim | `requirements.txt` (vêm com o ifcopenshell) | Nenhum uso direto |
| pypdf | 6.17.0 | BSD-3-Clause, puro Python, sem dependências | Sim | `requirements.txt` (R.7b, 05/12/2026) | Marcadores (sumário lateral) no PDF do relatório completo (`estructo/pdf_marcadores.py`) |
| reportlab (com pillow e charset-normalizer) | 5.0.1 | BSD (pillow MIT-CMU/HPND, charset-normalizer MIT) | Sim | `requirements.txt` (P.7f, 14/11/2026) | PDF vetorial da folha |
| rl_accel | 0.9.0 | BSD (ReportLab Inc., LICENSE.txt da wheel), sem dependências | Sim | `requirements.txt` (EM.13, Eng. Rodrigo 13/12/2026) | Acelerador em C do reportlab (`fp_str`, base 85 e afins): o mesmo PDF, mais rápido |
| VTK | 9.5.2 | BSD-3-Clause | Sim | `requirements.txt` (ADR-0005 aprovado em 09/11/2026) | Renderer 3D (G02, ADR-0005) |
| pyclipper (Clipper 6) | 1.3.0.post6 | MIT (ligação); Clipper: Boost Software License 1.0 | Sim | `requirements.txt` (J.1n, 09/11/2026) | Diferença de polígonos: encontros na vista 3D (VIS-09) |
| manifold3d | 4.0.0 | Apache-2.0 (Manifold, Emmett Lalish e outros; traz Clipper2, Boost Software License 1.0, e oneTBB, Apache-2.0), só depende do numpy | Sim | `requirements.txt` (N.5, ADR-0020, 23/12/2026) | União, diferença e interseção dos sólidos de volumetria (`estructo/geometria/booleanas.py`) |
| segno | 1.6.6 | BSD-3-Clause, puro Python, sem dependências | Sim | `requirements.txt` (G.10b4, 28/11/2026) | QR code do modelo 3D na folha «Perspectivas da estrutura» |
| XlsxWriter | 3.3.5 | BSD-2-Clause, puro Python, sem dependências | Sim | `requirements.txt` (AS.8, 26/12/2026) | Lista de material das estruturas metálicas em planilha `.xlsx` (`estructo/aplicacoes/planilha_aco.py`) |
| zxing-cpp | 3.2.0.post1 | Apache-2.0 | Sim | `requirements-dev.txt` (só testes, G.10b4, 28/11/2026) | Oráculo: lê o QR code desenhado na folha |
| ruff | 0.17.6 | MIT | Sim | `requirements-dev.txt` (só testes, revisão do código I4, 10/12/2026) | Verificador de importações sem uso (`tests/test_sem_importacoes_sobrando.py`) |
| pyqtgraph | 0.13.7 | MIT (conferida no METADATA da wheel); depende só de numpy e do PySide6 já em uso | Sim | `requirements.txt` (U.12a, 12/11/2026; D-233) | Curvas 2D de interação do pilar (Mx-My e N-M) |
| Pillow | 12.3.0 | MIT-CMU (HPND) | Sim | Só ferramenta `tools/splash/` e `tools/digitalizacao_xi/` (não vai no app) | Composição da arte da tela de carregamento |
| PySide6-Addons | 6.12.0 | LGPL-3.0 (também GPL-2/3 ou comercial) | Sim (LGPL, ligação dinâmica) | Ensaio I.2 | QtWebChannel (ponte do three.js) |
| PySide6-WebEngine | 6.12.0.140 | LGPL-3.0 (também GPL-2/3 ou comercial); traz o Chromium (BSD e outras permissivas) | Sim (LGPL, ligação dinâmica; sem codecs proprietários) | Ensaio I.2 | QWebEngine (candidato three.js) |
| psutil | 7.2.2 | BSD-3-Clause | Sim | Ensaio I.2 (só medição) | RAM do ensaio |
| three.js | r170 (0.170.0) | MIT | Sim | Ensaio I.2: cópia em `tools/ensaio_renderer/web/` com a licença (e `web/addons/`: pós-processamento, GTAO e linhas largas de `examples/jsm`, mesma licença) | Renderer 3D (G02) e viewer web (G14V) |
| Open CASCADE | — | LGPL-2.1 com exceção | Sim (LGPL) | Candidata | Kernel geométrico (G03) |
| LibreDWG | — | GPL-3.0+ | **Não** (GPL) | Descartada com a mudança de licença | DWG (G03): avaliar SDK da ODA (comercial) ou ODA File Converter |
| CalculiX | — | GPL-2.0 (os cabeçalhos citam só a versão 2; conferir) | Só como programa separado, a confirmar | Candidata com ressalva | Solver (G04) |
| Code_Aster | — | GPL-3.0 | Só como programa separado, a confirmar | Candidata com ressalva | Solver (G04) |
| OpenSees | — | Licença própria da UC Berkeley | Só como referência | Não usar como dependência | Comparação |
| Pacote Python `TQS` (TQS Informática) | 3.0.23 | Própria: uso só em conjunto com o software TQS | Não se distribui: não entra no repositório nem no instalador | Externa, da instalação do TQS do usuário (T.11a, 27/11/2026) | Ida Estructo → TQS: o script `tools/tqs_ponte/` o importa em tempo de execução de `TQSW\EXEC\Python` |
| Fontes OpenGost Type A TT e Type B TT | 0.3 (arquivos do usuário, 11/11/2026) | SIL Open Font License 1.1 | Sim (a OFL deixa distribuir com programa comercial; a fonte não pode ser vendida sozinha) | `estructo_ui/tema/fontes/` com o `OFL.txt` | Fonte padrão dos textos (J.18d) |
| Fonte Liberation Sans (Regular, Bold, Italic, BoldItalic) | 2.1.5 | SIL Open Font License 1.1 | Sim (a OFL deixa distribuir com programa comercial; a fonte não pode ser vendida sozinha; Reserved Font Name «Liberation», usada sem modificação) | `estructo/desenho/fontes/` com o `OFL.txt` | Fonte embutida do memorial em PDF, com a métrica da Arial (M.8, 28/11/2026) |
| Fontes GOST 2.304 e GOST type A | — | "All rights reserved" (sem licença de distribuição) | **Não vão com o programa** | Só lidas da pasta de fontes do usuário ou da instalação do Windows (D-80) | Opção de fonte |

Pendências: a licença de cada candidata é conferida de novo na versão escolhida pelo ADR do gate.

### Ferramentas do instalador (G15.1, 28/11/2026; não vão no programa, só geram o executável)

| Ferramenta | Versão | Licença | Uso comercial fechado | Observação |
|---|---|---|---|---|
| PyInstaller | 6.16.0 (`requirements-instalador.txt`) | GPL-2.0 com exceção do bootloader | Sim: a exceção permite distribuir o executável gerado sob qualquer licença | Só no build (`instalador/construir.ps1`) |
| PyO3 (pyo3, pyo3-ffi, pyo3-macros, pyo3-build-config; com heck, libc, once_cell, portable-atomic, proc-macro2, quote, syn, target-lexicon, unicode-ident) | 0.30.1 (`nucleo/Cargo.lock`) | MIT OR Apache-2.0 (target-lexicon Apache-2.0 com exceção LLVM; unicode-ident também Unicode-3.0, só na compilação) | Sim | Núcleo compilado `estructo_nucleo` (ADR-0017), opcional: sem ele o Python de referência roda | Primitivas geométricas em Rust (ponto no polígono, recorte convexo e momentos, trecho de segmento fora das peças) |
| maturin | 1.16.0 (`requirements-instalador.txt`) | MIT OR Apache-2.0 | Sim | Só no build (`instalador/construir.ps1` e o job «núcleo Rust» do CI) | Compila o `estructo_nucleo` (ADR-0017) |
| cc (com find-msvc-tools e shlex) | 1.15.0 (`nucleo/Cargo.lock`) | MIT OR Apache-2.0 | Sim | Só na compilação do `estructo_nucleo` (IU.F163) | Compila o Clipper 6.4.2 em C++ junto com o núcleo |
| Clipper (C++, cópia do pyclipper 1.3.0.post6 em `nucleo/clipper/`) | 6.4.2 | Boost Software License 1.0 | Sim | Dentro do `estructo_nucleo` (IU.F163); o mesmo código que o pyclipper já traz | Diferença e interseção de polígonos do recorte da edição do 3D no núcleo, iguais às do pyclipper |
| Rust (compilador e biblioteca padrão) | estável (1.97 no teste) | MIT OR Apache-2.0 | Sim | Só no build | Linguagem do `estructo_nucleo` (ADR-0017) |
| Inno Setup | 6.x (instalado no Predator) | Licença própria do Inno Setup (livre, inclusive comercial) | Sim | Compila `instalador/estructo.iss` |
| Sedes dos municípios (`estructo/normas/dados/municipios.csv`, de github.com/kelvins/municipios-brasileiros, dados do IBGE) | dezembro/2026 | MIT, © 2016 Kelvin S. do Prado | Sim | Dado no pacote (`estructo/normas/municipios.py`, VN.7) | V0 pelo município no mapa de isopletas |
