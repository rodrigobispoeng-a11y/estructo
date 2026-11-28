## 28/11/2026 — P.6h8a: cortina atirantada (linhas de tirantes)

- D-686 decidida nos cartões (só tirantes agora; fases automáticas com a folga nos Critérios; z do topo).
- `modelo/cortinas.LinhaTirante` (unidades internas: rad, m², MPa) e `CortinaEstacas.linhas_tirante`, com validação e
  arquivo; `linha_para_app` converte para o app.
- `dimensionamento.projeto_da_cortina`: linhas e fases pelo gerador do app (`tirantes.gerar_fases`), folga no critério
  novo `cortinas_folga_fase_tirante` (0,50 m); tirantes com lajes travando dá erro (P.6h8b).
- Painel da cortina: grupo «Tirantes» com o botão «Tirantes…» e a janela `janelas/tirantes_cortina.py` (comando de
  domínio, desfaz). Captura em `docs/capturas/P.6h8-tirantes-cortina.png`.
- Oráculo: caso C11 do `tools/comparar_cortina_murocalc.py` (MuroCalc com a tabela e o «Gerar»): todos os valores
  iguais; força no tirante e bulbo à mão. Testes `tests/test_cortina_p6h8.py`; listas da Central atualizadas (+1).

Pendências: P.6h8b (tirantes + lajes), P.6h8c (desenho dos tirantes na folha).
