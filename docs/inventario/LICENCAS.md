# Registro de licenças

O Estructo é GPL-3.0. Toda dependência entra nesta tabela antes de ir para `requirements.txt`.
"Em uso" = já está nos requirements; "Candidata" = citada no PLANEJAMENTO, entra só com ADR.
Licenças conferidas nas páginas oficiais dos projetos; confirmar de novo na versão fixada ao adotar.

| Pacote | Versão | Licença | Compatível com GPL-3.0 | Estado | Uso |
|---|---|---|---|---|---|
| PySide6-Essentials (e shiboken6) | 6.12.0 | LGPL-3.0 (também GPL-2/3 ou comercial) | Sim | Em uso | Interface (ADR-0002) |
| pytest | 9.2.0 | MIT | Sim | Em uso (só desenvolvimento) | Testes |
| pytest-qt | 4.5.0 | MIT | Sim | Em uso (só desenvolvimento) | Testes de tela |
| numpy | — | BSD-3-Clause | Sim | Candidata | Cálculo |
| scipy | — | BSD-3-Clause | Sim | Candidata | Cálculo, solver esparso |
| ezdxf | — | MIT | Sim | Candidata | DXF |
| ifcopenshell | — | LGPL-3.0 | Sim | Candidata | IFC (G03) |
| reportlab | — | BSD | Sim | Candidata | PDF |
| VTK | — | BSD-3-Clause | Sim | Candidata | Renderer 3D (G02) |
| three.js | — | MIT | Sim | Candidata | Viewer web (G14V) |
| Open CASCADE | — | LGPL-2.1 com exceção | Sim | Candidata | Kernel geométrico (G03) |
| LibreDWG | — | GPL-3.0+ | Sim | Candidata | DWG (G03) |
| CalculiX | — | GPL-2.0+ (conferir) | Sim, como processo externo | Candidata | Solver (G04) |
| Code_Aster | — | GPL-3.0 | Sim, como processo externo | Candidata | Solver (G04) |
| OpenSees | — | Licença própria da UC Berkeley | Só como referência | Não usar como dependência | Comparação |

Pendências: a licença de cada candidata é conferida de novo na versão escolhida pelo ADR do gate.

## Dados de terceiros distribuídos

| Dado | Versão | Licença | Compatível com GPL-3.0 | Arquivo | Uso |
|---|---|---|---|---|---|
| Natural Earth, `ne_50m_admin_1_states_provinces` (github.com/nvkelso/natural-earth-vector, ramo master, VERSION 5.2.0-pre, baixado em 05/11/2026) | 5.2.0-pre | Domínio público (naturalearthdata.com/about/terms-of-use) | Sim | `estructo/dados/brasil_ufs.geojson` (só Brasil, 27 UFs, coordenadas com 4 casas; origem e licença no próprio arquivo) | Contorno do Brasil e das UFs no mapa de isopletas (C.12.3) |

Não distribuído (direito autoral): a figura das isopletas da NBR 6123 e qualquer digitalização
dela. O arquivo de isopletas é do escritório e fica fora do repositório (`docs/formatos/isopletas.md`).

## Ícones

Família única de ícones SVG de traço fino desenhada para o próprio Estructo (`estructo_ui/tema/icones/`),
sem dependência externa; licença do projeto (GPL-3.0). D.4.1 acrescentou `ajuda.svg` (ⓘ do botão de
ajuda), no mesmo traço (1,5 px, cantos arredondados, cor `texto_secundario`).
