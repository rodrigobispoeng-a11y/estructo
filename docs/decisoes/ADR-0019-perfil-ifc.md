# ADR-0019 — Perfil IFC da exportação
Estado: Proposto; em uso por ordem do Eng. Rodrigo de 23/12/2026 («prossiga sem parar adotando as recomendações sem
minha intervenção; ao final eu verifico»), à espera da conferência final | Data: 23/12/2026 | Gate: G03

## Problema
A exportação IFC nasceu em 28/11/2026 (`bim/exportar_ifc.py`) sem o ADR previsto no PLANEJAMENTO (15.3 e 15.4). A
volumetria (N.6) e os cabos das vigas (W.8b) esperavam por ele. Este registro fixa o perfil já em uso e o completa.

## Alternativas consideradas
1. **IFC4 com sólidos varridos e malhas fechadas, pelo IfcOpenShell**: é o que Revit, Navisworks, Solibri e Trimble Connect
   leem; já está no projeto (LGPL-3.0 por import dinâmico, ADR-0014).
2. IFC2x3: mais antigo, sem `IfcTriangulatedFaceSet` e com armadura mais pobre.
3. IFC4x3: voltado a infraestrutura, com suporte ainda desigual nos programas dos parceiros.

## Escolha proposta
Alternativa 1, com estas regras:
- **Unidades e lugar:** m, rad; um `IfcBuildingStorey` por pavimento; origem compartilhada em `IfcMapConversion`.
- **Identidade:** GlobalId estável pela identidade do elemento (na barra, a posição e a ordem dela) e pela
  ocorrência; acrescentar outras peças ao modelo não o muda.
- **Estrutura:** classe por tipo (`CLASSES`), sólido extrudado ou malha fechada, material por classe de concreto.
- **Armadura e cabos:** `IfcReinforcingBar`, `IfcTendon` e `IfcTendonAnchor`, com sólido varrido por disco.
- **Volumetria:** classe não estrutural escolhida por objeto (padrão `IfcBuildingElementProxy`; lista em
  `CLASSES_IFC_VOLUMETRIA`), geometria exata da primitiva, material de aparência e atributos em `Estructo_Atributos`.
  Sem fck, sem Pset estrutural e sem Qto, para não somar no quantitativo de concreto.
- **Conferência automática:** esquema IFC4 com as regras EXPRESS (`ifcopenshell.validate`) e geometria lida de volta.

## Consequências
O dono do arquivo passa a sair com `ChangeAction` NOCHANGE: ADDED sem data de modificação quebra a regra
`CorrectChangeAction` do IFC4.

## Condição de revisão
Exigência de outro esquema por um cliente ou perda de informação comprovada num dos programas de coordenação.
