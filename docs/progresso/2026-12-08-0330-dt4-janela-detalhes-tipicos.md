## 08/12/2026 — DT.4 Janela Detalhes típicos no padrão de aparência

- Item: DT.4 da frente DET. TÍPICOS («captura da janela com o botão novo» do DT.1). A captura mostrou a janela fora
  das regras de 06/12/2026 da frente «Aparência e botões» (botões só de texto numa fila de 9, que forçava 1220 px de
  largura; prévia em traço único, sem chamadas, cotas e cores das camadas). Ajustada no mesmo item (regra 14 das
  threads: melhorias de apresentação por conta própria).
- O que mudou (só tela; nenhum cálculo):
  - `estructo_ui/janelas/detalhes_tipicos.py`: ferramentas em botões grandes (32 px, rótulo embaixo) em três grupos,
    Biblioteca («Atualizar pela padrão»), Cadastrar (Importar DXF, Importar pasta, Separar folha DXF, Da seleção na
    planta) e Detalhe (Editar, Apagar); «Inserir na planta» com ícone ao lado do Fechar; Nome, Escala e Unidade do DXF
    numa linha; título «Detalhes (n)» e busca em todas as categorias (nome ou descrição; mostra a categoria do achado);
    coluna de categorias estreita, a largura vai à prévia.
  - Prévia = o desenho do editor e da folha (`VistaDocumento`: Romans, chamadas, cotas, hachuras, cores das camadas no
    fundo do CAD), do tamanho da área e redesenhada ao redimensionar; detalhe que o editor não abre cai no esboço antigo.
    A imagem do detalhe BIM deixa de sair de cabeça para baixo (a vista não é mais espelhada).
  - `estructo_ui/folha/desenho_vista.py`: `imagem_da_cena` separada de `previa_do_documento` (mesmo desenho).
  - Ícones novos: dt_importar_dxf, dt_importar_pasta, dt_separar_folha (selo índigo), dt_da_selecao e
    inserir_detalhe_tipico (selo verde), editar_detalhe_tipico (selo âmbar).
- Testes: `tests/test_detalhes_tipicos_janela_dt4.py` (4): botões grandes com desenho próprio, prévia do tamanho da área
  com o desenho, busca e quantidade, janela em 1366 px sem texto cortado.
- Capturas: /mnt/project-files/estructo/det-tipicos/dt4/ (antes × depois, tema escuro, 1366 px, busca). Não vão ao
  repositório: mostram a biblioteca padrão do escritório.
- Pendências: ok visual do Eng. Rodrigo. Dúvidas: nenhuma (faixa D-1382..1389 sem uso).
