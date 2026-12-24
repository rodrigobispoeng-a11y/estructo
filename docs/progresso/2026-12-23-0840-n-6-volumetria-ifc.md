## 23/12/2026 — N.6: volumetria no IFC com a primitiva exata, a classe e os atributos

- Conferência do grupo «BIM e IA»: processar, tabelas de resultados, detalhar e emitir folhas pela IA (M.3 e M.4) já
  estavam na main, com todos os subitens feitos; faltava só marcar os itens-mãe (M.2d, M.3, M.4).
- Antes: o sólido de volumetria saía no IFC como malha, sempre `IfcBuildingElementProxy`, com material «Concreto
  armado», fck e volume no quantitativo; a classe escolhida no painel e os atributos do usuário eram ignorados.
- Agora (`estructo/bim/volumetria_ifc.py`): extrusão (retângulo, círculo, contorno) e revolução exatas; a varredura
  segue em malha fechada, que já é exata por ter só faces planas. Classe do painel, cor e transparência, material
  «<aparência> (volumetria)», Pset `Estructo` e, quando houver atributos, Pset `Estructo_Atributos`. Sem fck e sem Qto.
- Perfil registrado no ADR-0019. O arquivo passou a cumprir a regra `CorrectChangeAction` do IFC4 (NOCHANGE).
- Testes: `tests/test_volumetria_ifc.py` (volumes e caixas à mão nos nove casos, sete classes, esquema IFC4 com regras
  EXPRESS, pavimento-tipo). As curvas são conferidas pela malha do leitor com folga de 2 %; o arquivo é exato.
- GlobalId das barras de armadura estável: usava a contagem de peças do arquivo e mudava quando o modelo crescia.
- Pendência: abrir num visualizador externo (Trimble Connect) na conferência final.
