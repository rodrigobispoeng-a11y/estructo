## 25/12/2026 — MET.30 Editor de desenho das peças metálicas

Pedido do Eng. Rodrigo (25/12/2026): clicar com o direito numa peça metálica, no modelador ou no 3D, leva direto ao editor do desenho (peça simples
ou conjunto), próprio da estrutura metálica, com as ferramentas do editor de desenhos de fabricação que ele usa.

- Botão direito na planta, no 3D, na vista de trabalho e na Estrutura 3D: «Editar desenho do conjunto» e «Editar desenho da peça simples»; a peça
  sem nada soldado tem um desenho só; a chapa abre o dela. Sem detalhamento, ele é gerado antes. O desenho do perfil sozinho é criado no primeiro
  uso, com desfazer, e o detalhamento seguinte o mantém em dia.
- `JanelaDesenhoMetalica` (`estructo_ui/folha/editor_metalica.py`) sobre a janela do editor de armaduras, que não muda para o concreto.
- 32 ferramentas (`estructo/desenho/ferramentas_metalica.py`): cotas em corrente (ortogonal, horizontal, vertical, livre, paralela, perpendicular,
  acumulada, angular, curva, raio, diâmetro), pôr e tirar ponto, mover a linha, combinar; símbolo de solda da AWS A2.4 pelos dois lados, ou o do
  modelo; marcas, notas com os dados da peça, marca de furos, nível, revisão, marca de corte; vista de detalhe ampliada; aparar, prolongar,
  quebrar, dividir, cópia paralela e arredondar canto.
- A cota mede a peça em mm, também na vista ampliada e na interrompida (`cotas_metalica`). A corrente gerada pela folha vira editável ao ser tocada.
- Solda, marca e cota têm uma geometria só para a tela e para o DXF (`simbolos_metalica.Partes`).
- Lista das peças do desenho no lugar da conferência dos ferros, com o que está sem marca.

Oráculos: as correntes da folha lidas de volta dão os números que ela escreveu; as outras medidas, contas à mão nos testes.

Ok visual do Eng. Rodrigo em 25/12/2026, 18h27 UTC.

**Pendências:** criar vista ou corte novo a partir do modelo é a MET.30b.
