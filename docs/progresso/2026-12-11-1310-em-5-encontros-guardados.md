## 11/12/2026 — EM.5: recorte 3D do edifício guardado à parte do da edição

- `encontros.recortar_encontros` guardava só o último recorte. A troca de desenho da emissão (EM.3) chega à vista 3D
  como edição (`somente` vazio) e apagava o recorte do edifício inteiro; a planta exportada para a folha seguinte
  (`quantitativos_planta._recortados`, tabela de consumo) refazia o edifício todo (27 s na OBRA-7). Agora dois
  guardados: o do edifício (`somente` None) e o da edição; a chave continua a de antes (todos os prismas e `somente`).
- Medida (OBRA-7, sem perfil, folhas 013 → 035 → 002 emitidas em sequência): locação 39,43 → 23,05 s; fôrmas e
  pilares iguais (dentro da variação); os 3 DXF iguais aos do EM.3.
- Teste: `tests/test_encontros_dois_guardados_em5.py` (oráculo: `_recortar_encontros` direto).
