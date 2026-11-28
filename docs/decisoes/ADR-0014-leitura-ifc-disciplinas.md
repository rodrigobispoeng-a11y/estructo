# ADR-0014 — Leitura dos IFC das outras disciplinas (compatibilização 3D)
Estado: Aprovado pelo Eng. Rodrigo em 28/11/2026 02h29 UTC (cartão «Posso usar o ifcopenshell para ler os IFC das
disciplinas?», opção «Sim, ifcopenshell (LGPL)») | Data: 28/11/2026 | Gate: G02 (vista 3D) / G11 (compatibilização)

## Problema
O Eng. Rodrigo pediu (27/11/2026, thread «Visualizador 3D») que o menu de compatibilização BIM abra o 3D da estrutura
e que nele se carreguem os IFC das outras disciplinas (arquitetura, hidráulica, sanitário, elétrica…), cada um
independente, com estilo próprio, todos na mesma vista e na mesma origem. Ler IFC exige interpretar o esquema
(IFC2x3, IFC4), os posicionamentos e as geometrias paramétricas (extrusões, booleanas, B-rep), não só malhas.

## Alternativas consideradas
1. **IfcOpenShell (LGPL-3.0)**: biblioteca de referência de IFC, lê IFC2x3/IFC4/IFC4x3 e triangula toda a
   geometria (Open CASCADE por baixo), converte a unidade do arquivo para m e aplica o posicionamento.
2. **Leitor próprio**: só IfcTriangulatedFaceSet e IfcFacetedBrep; os IFC de arquitetura e instalações usam
   extrusões, booleanas e tubos, que ficariam de fora ou incompletos.
3. **Não ler IFC**: a compatibilização ficaria só nas anotações, sem a interferência vista no 3D.

## Evidências
- Teste `tests/test_ifc_disciplinas.py`: IFC4 escrito à mão em milímetros (parede 2000 × 1000 × 3000 mm em
  x = 10000 mm) lido com a caixa (9, −0,5, 0) a (11, 0,5, 3) m: unidade e posição corretas, mesma origem.
- Wheel `ifcopenshell-0.9.0.post1-py313-none-win_amd64` publicada no PyPI (conferida em 28/11/2026).

## Restrições
LGPL só com ligação dinâmica e as obrigações registradas (CLAUDE.md): o módulo é importado em tempo de execução, fica
como pacote separado na instalação (o usuário pode trocá-lo) e o aviso de licença vai com o instalador.

## Escolha
Alternativa 1. `estructo/bim/leitura_ifc.py` (sem Qt) lê as malhas em coordenadas de mundo, em m, sem deslocar a
origem; o projeto guarda só o caminho e o estilo de cada IFC (`Edificio.modelos_ifc`, fora da assinatura do modelo).

## Consequências
- Arquivos IFC grandes levam alguns segundos na primeira leitura (cache por arquivo e data na sessão).
- A exportação IFC do Estructo (perfil IFC do G03) não é decidida aqui.

## Condição de revisão
Mudança da licença do IfcOpenShell, falta de wheel para a versão do Python do projeto ou leitura lenta demais nos IFC
reais do escritório.
