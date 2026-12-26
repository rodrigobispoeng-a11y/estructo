## 28/11/2026 — Piscina: borda infinita (nível d'água por bacia, D-832)

- `Parede.borda_infinita` (modelo e painel da parede, grupo Água).
- `piscinas.modelo.niveis_por_bacia`: as arestas de cada região de água, nas faces das paredes, dizem o que há do outro
  lado; paredes sem a marca ligam as regiões numa bacia, a borda marcada separa e limita as duas. Nível da bacia = menor
  topo dos limites − folga; `EntradaPiscina.niveis_agua` por região, `nivel_agua` = o maior (wk).
- `piscinas.analise`: `EntradaPiscina.nivel_em(p)`, `Malha.nivel_lado` por casca (parede: os dois lados no centro da
  casca; fundo: a região da casca), `pressao_lado(..., zw)` e a carga d'água do fundo pela bacia.
- Teste `tests/test_piscina_borda_infinita.py` com contas à mão (tanque 1,15 m e calha 0,60 m; 12,75 e 7,25 kPa no pé
  das paredes; 11,5 e 6,0 kPa no fundo). Sem a marca, o resultado é o de antes (todos os testes da piscina passam).
- Pendência: ok do Eng. Rodrigo na D-832 (lâmina sobre a borda não considerada).
