# Decisões de arquitetura (ADR)

Um arquivo por decisão: `ADR-NNNN-<tema>.md`. Estado: Proposto → Aprovado (com data e
"Eng. Rodrigo") → Substituído por ADR-NNNN. Só o Eng. Rodrigo muda o estado para Aprovado.

Modelo:

```
# ADR-NNNN — <tema>
Estado: Proposto | Data: <dd/mm/aaaa> | Gate: <Gxx>

## Problema
## Alternativas consideradas
## Evidências (medições, protótipos, links)
## Restrições (licença proprietária de uso comercial desde 07/11/2026, Windows, hardware de referência, PLANEJAMENTO)
## Escolha proposta
## Consequências
## Condição de revisão
```

Propostas em 08/11/2026 (E.10): ADR-0004 formato de projeto, ADR-0005 renderer 3D, ADR-0006
geometria do modelador e planta de lançamento.

Proposto em 14/11/2026 (G03, pedido do coordenador): ADR-0013 saída em DWG (ODA File Converter agora, SDK da ODA antes da venda se a ODA não aceitar).

Aprovado em 12/11/2026: ADR-0007 editor gráfico e de armaduras (Fase P).

Proposto em 12/11/2026 (M.1): ADR-0008 servidor MCP para controle por IA (Fase M).

Aprovado em 12/11/2026 (S.1): ADR-0009 backend do solver linear de barras espaciais (G04), com a regra do v_ref (D-92).

Decisões previstas no PLANEJAMENTO: unidades canônicas e toolkit de interface (Fase A.3),
formato de projeto (G01), renderer 3D (G02), motor vetorial 2D, kernel geométrico, biblioteca DWG
e perfil IFC (G03), backend de solver (G04).

Proposto em 12/11/2026: ADR-0010 motor de blocos sobre estacas (Fase Q).

Aprovado em 12/11/2026 (U.0): ADR-0011 motor de pilares (Fase U, G10P).

Aprovado em 13/11/2026: ADR-0012 elemento de casca plana (muro integrado S.7, escadas K.9d; D-193).
