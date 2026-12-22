## 20/12/2026 — JA.27: Seção oblíqua montada de fora para dentro

Notebook (OBRA-7, main eccce37, `perfil_comando_janela.py` PERFIL=1a, comando 1060 ms, construtor 999 ms):
`QScrollArea.setWidget` 0,374 s (a rolagem recebia o formulário já cheio), `QBoxLayout.addWidget` 0,137 s,
`setStyleSheet` 0,085 s (a folha da ferramenta posta no fim, sobre a árvore inteira), pyqtgraph 0,106 s, cálculo da
abertura 0,076 s. Medida de 4 processos novos, alternados: 1ª abertura comando ~836 ms (786–1201).

- `estructo_ui/ferramenta_isolada.py`: `aplicar_estilo(raiz, so_folha=True)` e `ajustar_tabelas(raiz)` separados.
- `estructo_ui/janelas/secao_obliqua.py`: a folha na raiz logo depois do `super().__init__`; cabeçalho, corpo, faixa,
  divisor, rolagem e abas montados e pendurados antes de encher o formulário e as abas; as linhas das tabelas no fim.

Medidas: só a folha antes (1º commit), notebook 1ª abertura ~836 → ~761 ms (727–826). Com a montagem de fora para
dentro, nuvem (xvfb, Mod-Padrao, 3 processos novos alternados, contra o 1º commit) construtor 282–299 → 182–208 ms; a
main ficava em 318–396 ms. Telas iguais pixel a pixel contra a main (`telas_iguais_janela.py`, 1920×1080 e 1366×768,
abertura e as três abas); `minimumSizeHint` 1093×427 → 1093×435 (a janela abre em 1500×900, sem efeito). Testes da
Seção oblíqua (13) passam. Sem mudança de tela.

Pendência: remedir a 1ª abertura no notebook.
