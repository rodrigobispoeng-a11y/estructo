## 05/12/2026 — CD.2b Tag inteligente em todos os editores

- Pedidos do Eng. Rodrigo (05/12/2026 03h08 e 03h09 UTC): «faça a tag inteligente comum a todos os editores»; «para as
  tags de viga e laje, deixe a dimensão em uma segunda linha».
- Modelador: comando «Tag inteligente» na aba Desenho › Chamadas (`desenho.tag_inteligente`, repetível); o 1º clique
  reconhece o pilar, a viga ou a laje do pavimento (`tag_inteligente.elemento_na_planta`), o 2º põe o texto; grava um
  texto com chamada de estilo «tag» (`JanelaPrincipal.criar_tag_inteligente`).
- Vista 3D (Detalhe BIM): a tag de um sólido sugere a descrição do elemento numa linha (`descricao_do_solido`, pelo id
  «<elemento>:<pavimento>:…»); a barra continua com a chamada da posição.
- Editores de desenho (armaduras, ampliado): já tinham desde o CD.2.
- Viga e laje com a dimensão na 2ª linha (`DUAS_LINHAS`); pilar numa linha (D-1101 atualizada).
- Testes: `tests/test_tag_inteligente_05_12.py` (17; oráculos da viga e da laje em duas linhas, 3D e modelador).
- Capturas: `docs/capturas/CD.2b-tag-inteligente-modelador.png` e `CD.2-tag-inteligente-folha.png` refeita.
- O editor da folha não tem ferramentas de anotação (só posiciona desenhos): fica sem a tag.
