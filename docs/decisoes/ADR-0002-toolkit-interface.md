# ADR-0002 — Toolkit de interface
Estado: Aprovado por Eng. Rodrigo em 05/11/2026 | Proposto em: 05/11/2026 | Gate: G00

## Problema
A Fase B constrói o shell do Conceito A: ribbon, árvore, abas de vista, inspector e painéis
acopláveis. Antes disso é preciso fixar o toolkit. O renderer 3D e o motor vetorial 2D **não** são
decididos aqui (G02 e G03); este ADR só exige que o toolkit consiga hospedá-los.

## Alternativas consideradas
1. **PySide6 (Qt 6, Qt Widgets) — proposta.** Binding oficial da Qt Company, LGPL-3.0.
2. **PyQt6.** Mesmo Qt, licença GPL-3.0 ou comercial. Funciona com GPL-3.0, mas prende quem
   quiser reutilizar partes do Estructo noutra licença e não traz ganho técnico sobre o PySide6.
3. **wxPython.** Nativo no Windows, mas sem docking e ribbon com a mesma maturidade, e com menos
   opções de integração com OpenGL/Vulkan modernos.
4. **Interface web (Electron, Tauri ou Streamlit como nos apps da família).** Bom para formulários,
   fraco para um aplicativo desktop com 3D pesado, desfazer fino e milhares de objetos; o
   Streamlit não serve a um modelador interativo.
5. **Qt Quick (QML).** Bonito para telas novas, mas tabelas editáveis, docking e árvores de
   propriedade são mais maduros em Qt Widgets. Pode entrar pontualmente depois.

## Evidências
- A.1: `PySide6-Essentials` 6.12.0 instala por pip, abre a janela e passa no CI em `windows-latest`
  com Qt `offscreen`; os testes de tela usam pytest-qt.
- Qt Widgets tem `QDockWidget` (painéis acopláveis, com o layout salvo por `QMainWindow.saveState`), `QUndoStack`
  (desfazer por comando), `QTreeView`/`QTableView` com modelos, e hospeda OpenGL/Vulkan (QOpenGLWidget,
  QWindow) e VTK, cobrindo os candidatos ao renderer do G02.
- Imagens do Conceito A (`design/conceitos/`): ribbon, árvore, abas, inspector e área inferior,
  todos componíveis com Qt Widgets.

## Restrições
GPL-3.0 (LGPL-3.0 é compatível), Windows 11, hardware de referência (RTX 3070, 16 GB), Python 3.13.

## Escolha proposta
- **PySide6 com Qt Widgets**, versão fixada em `requirements.txt` (hoje `PySide6-Essentials==6.12.0`).
  Os módulos extras (`PySide6-Addons`: 3D, WebEngine, Charts) só entram quando um ADR pedir.
  Atenção: Qt Charts, Qt Data Visualization e Qt Graphs são GPL-3.0 ou comercial (não LGPL).
  Compatíveis com o Estructo GPL-3.0, mas tornam GPL a obra que os usar; registrar no LICENCAS.md.
- **Ribbon próprio**: o Qt não tem ribbon nativo. Será um widget do Estructo (abas de `QTabBar` +
  grupos de `QToolButton`) alimentado pelo registro central de comandos (B.4), sem dependência
  externa.
- Estilo pela folha de estilo Qt gerada dos tokens de `estructo_ui/tema/` (B.1).
- `estructo/` continua sem importar Qt (teste `test_dominio_nao_importa_qt`).

## Consequências
- A distribuição para terceiros (fase de código aberto) deve permitir trocar as bibliotecas do Qt
  (obrigação da LGPL); com instalação por pip isso já vale. Um instalador futuro precisa manter o
  Qt como biblioteca dinâmica.
- O ribbon próprio custa algum trabalho em B.2 e B.4, mas fica sob nosso controle.
- Testes de tela rodam em `offscreen` no CI; capturas visuais saem do mesmo modo.

## Condição de revisão
Revisar se o renderer escolhido no G02 não se integrar bem a uma janela Qt (medido em protótipo),
ou se uma versão do PySide6 quebrar compatibilidade com Python 3.13.
