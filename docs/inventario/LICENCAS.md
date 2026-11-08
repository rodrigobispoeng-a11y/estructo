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
| numpy | — | BSD-3-Clause | Sim | Candidata | Cálculo |
| scipy | — | BSD-3-Clause | Sim | Candidata | Cálculo, solver esparso |
| ezdxf | — | MIT | Sim | Candidata | DXF |
| ifcopenshell | — | LGPL-3.0 | Sim (LGPL, ligação dinâmica) | Candidata | IFC (G03) |
| reportlab | — | BSD | Sim | Candidata | PDF |
| VTK | — | BSD-3-Clause | Sim | Candidata | Renderer 3D (G02) |
| three.js | — | MIT | Sim | Candidata | Viewer web (G14V) |
| Open CASCADE | — | LGPL-2.1 com exceção | Sim (LGPL) | Candidata | Kernel geométrico (G03) |
| LibreDWG | — | GPL-3.0+ | **Não** (GPL) | Descartada com a mudança de licença | DWG (G03): avaliar SDK da ODA (comercial) ou ODA File Converter |
| CalculiX | — | GPL-2.0 (os cabeçalhos citam só a versão 2; conferir) | Só como programa separado, a confirmar | Candidata com ressalva | Solver (G04) |
| Code_Aster | — | GPL-3.0 | Só como programa separado, a confirmar | Candidata com ressalva | Solver (G04) |
| gmsh | — | GPL-2.0+ com exceções nomeadas; licença comercial dos autores | **Não** no mesmo processo (o módulo Python carrega a biblioteca); só como programa separado ou com licença comercial | Candidata com ressalva | Malha do MEF (G04), usada pelo BlocoCalc |
| OpenSees | — | Licença própria da UC Berkeley | Só como referência | Não usar como dependência | Comparação |

Pendências: a licença de cada candidata é conferida de novo na versão escolhida pelo ADR do gate.
